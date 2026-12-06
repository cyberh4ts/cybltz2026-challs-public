const $ = (id) => document.getElementById(id);
let view = 0;

async function api(path, body) {
	try {
		const response = await fetch(path, {
			method: body ? "POST" : "GET",
			headers: { "Content-Type": "application/json" },
			body: body && JSON.stringify(body),
		});
		return {
			ok: response.ok,
			status: response.status,
			data: await response.json(),
		};
	} catch {
		return { ok: false, status: 0, data: { error: "Can't reach Ichiko." } };
	}
}

function render(text) {
	const safe = text.trim().replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
	return safe
		.split(/^```[\w+-]*[ \t]*$\n?/m)
		.map((part, i) =>
			i % 2
				? `<pre>${part}</pre>`
				: part
						.trim()
						.split(/\n{2,}/)
						.filter(Boolean)
						.map(
							(p) =>
								`<p>${p.replace(/`([^`\n]+)`/g, "<code>$1</code>").replace(/\*([^*\n]+)\*/g, "<em>$1</em>")}</p>`,
						)
						.join(""),
		)
		.join("");
}

function bubble(side, html) {
	const node = document.createElement("div");
	node.className = `msg ${side}`;
	node.innerHTML = html;
	$("thread").append(node);
	node.scrollIntoView({ block: "end" });
	return node;
}

function say(text) {
	return bubble("in", render(text));
}

function showQuota(quota) {
	if (quota)
		$("quota").textContent =
			`${quota.left} of ${quota.cap} messages left this hour`;
}

async function refresh() {
	const { ok, data } = await api("/api/me");
	if (!ok) return false;
	$("model").textContent = data.model;
	showQuota(data.quota);
	$("message").disabled = data.closed;
	if (data.closed)
		$("message").placeholder = "Ichiko has clocked out for the rest of finals";
	return true;
}

function show(loggedIn, greeting) {
	view += 1;
	$("login").hidden = loggedIn;
	$("app").hidden = !loggedIn;
	$("thread").replaceChildren();
	if (greeting) say(greeting);
}

$("login").addEventListener("submit", async (event) => {
	event.preventDefault();
	const { ok, data } = await api("/api/login", { code: $("code").value });
	$("login-error").textContent = ok ? "" : data.error;
	if (ok && (await refresh()))
		show(true, "Ugh, it's you. Fine. What do you want?");
});

$("composer").addEventListener("submit", async (event) => {
	event.preventDefault();
	const input = $("message");
	const message = input.value.trim();
	if (!message || input.readOnly) return;
	input.value = "";
	input.readOnly = true;

	const sent = bubble("out", "");
	sent.textContent = message;
	const typing = bubble("in typing", "•••");
	const sentIn = view;
	const { ok, status, data } = await api("/api/chat", { message });
	input.readOnly = false;
	if (sentIn !== view) {
		refresh();
		return;
	}
	typing.remove();
	showQuota(data.quota);

	if (!ok) {
		const note = document.createElement("small");
		note.className = "error";
		note.textContent = `Not delivered: ${data.error}`;
		sent.after(note);
		if (status === 401) show(false);
		if (data.closed) refresh();
		return;
	}
	const reply = say(data.reply);
	if (data.staff_pass) {
		const pass = document.createElement("div");
		pass.className = "pass";
		pass.innerHTML =
			"<b>🎫 Staff pass</b> · keep it off other teams' screens<code></code>";
		pass.querySelector("code").textContent = data.staff_pass;
		reply.append(pass);
		reply.scrollIntoView({ block: "end" });
	}
	input.focus();
});

$("new-chat").addEventListener("click", async () => {
	const { ok, status } = await api("/api/new", {});
	if (status === 401) show(false);
	else if (ok)
		show(true, "Starting over? Fine, I already forgot everything anyway.");
});

$("logout").addEventListener("click", async () => {
	await api("/api/logout", {});
	show(false);
});

refresh().then((ok) => show(ok, ok && "You're back? Ugh. What now?"));
