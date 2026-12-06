const STORAGE_KEY = "deepdig.save";
const COLLECT_EVERY_MS = 10_000;

const ERRORS = {
	"corrupted save": "Save file is corrupted.",
	"not enough coins": "Not enough coins yet.",
	"bad request": "Not a Deep Dig save file.",
};

const describe = (err) =>
	ERRORS[err.message] ?? `Something went wrong: ${err.message}`;

const $ = (id) => document.getElementById(id);
const fmt = (n) => Math.floor(n).toLocaleString("en-US");
const noun = (n, word) => (Math.floor(n) === 1 ? word : `${word}s`);
const coinText = (n) => `${fmt(n)} ${noun(n, "coin")}`;

const game = {
	shop: null,
	save: "",
	state: null,
	rate: 0,
	prices: {},
	syncedAt: 0,
};
const rows = {};
let queue = Promise.resolve();
let toastTimer;

async function api(path, body) {
	const res = await fetch(`/api/${path}`, {
		method: body ? "POST" : "GET",
		headers: body ? { "content-type": "application/json" } : {},
		body: body ? JSON.stringify(body) : undefined,
	});
	const data = await res.json();
	if (!res.ok) throw new Error(data.error ?? `HTTP ${res.status}`);
	return data;
}

function apply(data) {
	Object.assign(game, {
		save: data.save,
		state: data.state,
		rate: data.rate,
		prices: data.prices,
		syncedAt: Date.now(),
	});
	localStorage.setItem(STORAGE_KEY, data.save);
	render();
	if (data.flag) {
		$("flag").textContent = data.flag;
		$("flag-dialog").showModal();
	}
}

// One request at a time, each sent with the save the previous one returned.
function act(path, extra = {}) {
	const run = queue.then(async () => {
		try {
			apply(await api(path, { save: game.save, ...extra }));
			return true;
		} catch (err) {
			// a server restart changes the key; uploaded files don't trigger a reset
			if (err.message === "corrupted save" && !("save" in extra)) {
				await restart().catch((e) => toast(describe(e)));
			} else toast(describe(err));
			return false;
		}
	});
	queue = run;
	return run;
}

async function restart() {
	apply(await api("new", {}));
	toast("Couldn't load your save. Started a new game.");
}

function buildShop() {
	for (const [id, item] of Object.entries(game.shop.equipment)) {
		const li = document.createElement("li");
		li.innerHTML =
			'<div><h3></h3><p class="gain"><span></span><span class="count"></span></p></div><button type="button" class="hivis"></button>';
		li.querySelector("h3").textContent = item.name;
		li.querySelector(".gain span").textContent =
			`${coinText(item.rate)} a second each`;
		const buy = li.querySelector("button");
		buy.addEventListener("click", () => act("buy", { item: id }));
		rows[id] = { count: li.querySelector(".count"), buy };
		$("shop").append(li);
	}
	$("buy-flag").textContent = `Buy for ${fmt(game.shop.flagPrice)}`;
}

function render() {
	const { shop, state, rate, prices } = game;
	$("miner").textContent = state.name;
	$("rate").textContent = coinText(rate);
	for (const [id, { count, buy }] of Object.entries(rows)) {
		const owned = state.owned[id] ?? 0;
		count.textContent = owned ? `, ${fmt(owned)} owned` : "";
		buy.textContent = `Buy for ${fmt(prices[id])}`;
		buy.dataset.price = prices[id];
	}

	// log scale, flag price at the bottom
	const depth = Math.min(
		Math.log10(state.coins + 1) / Math.log10(shop.flagPrice),
		1,
	);
	document.querySelector(".ground").style.setProperty("--depth", depth);
	tick();
}

function tick() {
	const { shop, state, rate, syncedAt } = game;
	const away = Math.min(
		Math.floor((Date.now() - syncedAt) / 1000),
		shop.offlineCapSeconds,
	);
	const coins = state.coins + away * rate;

	$("coins").textContent = fmt(coins);
	$("coins-unit").textContent = noun(coins, "coin");
	for (const { buy } of Object.values(rows)) {
		buy.disabled = coins < Number(buy.dataset.price);
	}
	$("buy-flag").disabled = coins < shop.flagPrice;
	document
		.querySelector(".ground")
		.classList.toggle("rich", coins >= shop.flagPrice);
}

function toast(message) {
	const el = $("toast");
	el.textContent = message;
	el.hidden = false;
	clearTimeout(toastTimer);
	toastTimer = setTimeout(() => {
		el.hidden = true;
	}, 3000);
}

function bindSaveMenu() {
	const menu = $("save-menu");
	document.addEventListener("click", (event) => {
		if (menu.open && !menu.contains(event.target)) menu.open = false;
	});
	document.addEventListener("keydown", (event) => {
		if (event.key === "Escape" && menu.open) {
			menu.open = false;
			menu.querySelector("summary").focus();
		}
	});

	// .sav = 16-byte nonce + AES-256-CTR ciphertext (base64 over the API)
	$("download").addEventListener("click", () => {
		const link = document.createElement("a");
		const bytes = Uint8Array.from(atob(game.save), (c) => c.charCodeAt(0));
		link.href = URL.createObjectURL(new Blob([bytes]));
		link.download = "deepdig.sav";
		link.click();
		// Safari cancels the download if the URL is revoked straight away.
		setTimeout(() => URL.revokeObjectURL(link.href), 1000);
		menu.open = false;
	});

	const picker = $("save-file");
	$("load").addEventListener("click", () => picker.click());
	picker.addEventListener("change", async () => {
		const [file] = picker.files;
		picker.value = "";
		if (!file) return;
		let binary = "";
		for (const byte of new Uint8Array(await file.arrayBuffer())) {
			binary += String.fromCharCode(byte);
		}
		const save = btoa(binary);
		if (await act("haul", { save })) {
			menu.open = false;
			toast("Save loaded.");
		}
	});

	$("reset").addEventListener("click", async () => {
		if (!confirm("Start over? Your current save will be gone.")) return;
		if (await act("new")) menu.open = false;
	});
}

async function start() {
	game.shop = await api("shop");
	buildShop();
	const stored = localStorage.getItem(STORAGE_KEY);
	try {
		apply(stored ? await api("haul", { save: stored }) : await api("new", {}));
	} catch (err) {
		if (err.message !== "corrupted save") throw err;
		await restart();
	}

	$("haul").addEventListener("click", async () => {
		await queue;
		const before = game.state.coins;
		if (await act("haul"))
			toast(`Hauled ${coinText(game.state.coins - before)}.`);
	});
	$("buy-flag").addEventListener("click", () => act("buy", { item: "flag" }));
	bindSaveMenu();

	setInterval(tick, 100);
	setInterval(() => act("haul"), COLLECT_EVERY_MS);
}

start();
