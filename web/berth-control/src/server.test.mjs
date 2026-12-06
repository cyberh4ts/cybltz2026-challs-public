import assert from "node:assert/strict";
import net from "node:net";
import { after, before, describe, test } from "node:test";
import { createBerthApiServer, createChallengeServer } from "./server.mjs";

const FLAG = "QA_ONLY_FLAG";
const RECORD = "BR42-TEST-RECORD";
const BOOKING = "BK-2602-1CBE3B57FA44037077A75FEF";

let desk;
let berthApi;
let base;
let berthBase;

/** Map the challenge's logical hostnames to the two in-process test servers. */
function resolveUrl(logical) {
	const url = new URL(logical);
	if (url.hostname === "public.afterlight.local")
		return base + url.pathname + url.search;
	if (url.hostname === "berth-api")
		return berthBase + url.pathname + url.search;
	throw new Error(`unexpected host ${url.hostname}`);
}

before(async () => {
	berthApi = createBerthApiServer({ releaseRecord: RECORD, log: () => {} });
	await new Promise((r) => berthApi.listen(0, "127.0.0.1", r));
	berthBase = `http://127.0.0.1:${berthApi.address().port}`;
	desk = createChallengeServer({
		flag: FLAG,
		releaseRecord: RECORD,
		resolveUrl,
		log: () => {},
	});
	await new Promise((r) => desk.listen(0, "127.0.0.1", r));
	base = `http://127.0.0.1:${desk.address().port}`;
});

after(() => {
	for (const s of [desk, berthApi]) {
		s.closeAllConnections();
		s.close();
	}
});

async function get(path, headers = {}) {
	const r = await fetch(base + path, { headers, redirect: "manual" });
	const text = await r.text();
	return { status: r.status, headers: r.headers, text };
}

async function post(path, body, json = true) {
	const r = await fetch(base + path, {
		method: "POST",
		headers: json
			? { "Content-Type": "application/json" }
			: { "Content-Type": "application/x-www-form-urlencoded" },
		body: json ? JSON.stringify(body) : new URLSearchParams(body).toString(),
	});
	return { status: r.status, text: await r.text() };
}

const REDIRECT = `/redirect?next=${encodeURIComponent("http://berth-api:8080/berths/42")}`;
const IMPORT = `/import?src=${encodeURIComponent(`http://public.afterlight.local:8080${REDIRECT}`)}`;

describe("booking capability", () => {
	test("import requires the exact sealed booking reference", async () => {
		for (const ref of [undefined, "wrong", "AF-2602"]) {
			const { status, text } = await get(
				IMPORT,
				ref ? { "X-Booking-Ref": ref } : {},
			);
			assert.equal(status, 403, String(ref));
			assert.ok(!text.includes("release_record"));
		}
	});
});

describe("source validation", () => {
	const bad = [
		"http://berth-api:8080/berths/42",
		"http://public.afterlight.local:8080@berth-api:8080/berths/42",
		"http://berth-api@public.afterlight.local:8080/sample",
		"http://public.afterlight.local.berth-api:8080/berths/42",
		"http://BeRtH-Api:8080/berths/42",
		"http://public.afterlight.local.:8080/sample",
		"http://public%2eafterlight.local:8080/sample",
		"http://127.0.0.1:8080/sample",
		"http://localhost:8080/sample",
		"http://[::1]:8080/sample",
		"http://2130706433:8080/sample",
		"http://0x7f000001:8080/sample",
	];
	test("only public.afterlight.local:8080 sources are accepted", async () => {
		for (const url of bad) {
			const { status, text } = await get(
				`/import?src=${encodeURIComponent(url)}`,
				{ "X-Booking-Ref": BOOKING },
			);
			assert.equal(status, 400, url);
			assert.ok(!text.includes("release_record"));
		}
	});

	test("a mixed-case public host is accepted and yields the public sample", async () => {
		const url = "http://PuBlIc.AfterLight.Local:8080/sample";
		const { status, text } = await get(
			`/import?src=${encodeURIComponent(url)}`,
			{ "X-Booking-Ref": BOOKING },
		);
		assert.equal(status, 200);
		const body = JSON.parse(text);
		assert.equal(body.release_record, "BR42-PUBLIC-SAMPLE");
		assert.equal(body.trust, "public");
		const claim = await post("/claim", { release_record: body.release_record });
		assert.equal(claim.status, 403);
		assert.ok(!claim.text.includes("flag"));
	});
});

describe("redirect-following import", () => {
	test("the redirector is a real bounded 302", async () => {
		const { status, headers } = await get(REDIRECT);
		assert.equal(status, 302);
		assert.equal(headers.get("location"), "http://berth-api:8080/berths/42");
	});

	test("a redirect loop is bounded and returns 502", async () => {
		const loop = `/import?src=${encodeURIComponent("http://public.afterlight.local:8080/loop")}`;
		const { status, text } = await get(loop, { "X-Booking-Ref": BOOKING });
		assert.equal(status, 502);
		assert.equal(JSON.parse(text).error, "import failed");
	});

	test("the import follows the redirect to the internal record", async () => {
		const { status, headers, text } = await get(IMPORT, {
			"X-Booking-Ref": BOOKING,
		});
		assert.equal(status, 200);
		assert.equal(
			headers.get("x-imported-from"),
			"http://berth-api:8080/berths/42",
		);
		const record = JSON.parse(text);
		assert.equal(record.berth, 42);
		assert.equal(record.release_record, RECORD);
		assert.equal(record.trust, "internal");
	});
});

describe("claim", () => {
	test("only the exact internal record returns the flag", async () => {
		for (const guess of [
			"BR42",
			"BR42-NIGHT-2602",
			RECORD.slice(0, 8),
			"BR42-PUBLIC-SAMPLE",
		]) {
			const { status, text } = await post("/claim", { release_record: guess });
			assert.equal(status, 403, guess);
			assert.ok(!text.includes("flag"));
		}
		for (const payload of [
			{ berth: 42 },
			{ release_record: RECORD, berth: 42 },
		]) {
			assert.equal((await post("/claim", payload)).status, 403);
		}
		const ok = await post("/claim", { release_record: RECORD });
		assert.equal(ok.status, 200);
		assert.equal(JSON.parse(ok.text).flag, FLAG);
	});

	test("the form encoding is accepted too", async () => {
		const ok = await post("/claim", { release_record: RECORD }, false);
		assert.equal(ok.status, 200);
		assert.equal(JSON.parse(ok.text).flag, FLAG);
	});
});

describe("shared-instance resilience", () => {
	test("hundreds of idle and slow-header sockets do not block players", async () => {
		const { port } = desk.address();
		const sockets = [];
		for (let i = 0; i < 300; i++) {
			const socket = net.connect(port, "127.0.0.1");
			socket.on("error", () => {});
			if (i % 2) socket.write("GET / HTTP/1.1\r\nHost: x\r\n");
			sockets.push(socket);
		}
		await new Promise((r) => setTimeout(r, 200));
		const ok = await post("/claim", { release_record: RECORD });
		assert.equal(JSON.parse(ok.text).flag, FLAG);
		for (const socket of sockets) socket.destroy();
	});

	test("a slow-header client is cut off by the header deadline", async () => {
		const { port } = desk.address();
		const socket = net.connect(port, "127.0.0.1");
		socket.on("error", () => {});
		socket.write("GET / HTTP/1.1\r\nHost: x\r\n");
		const trickle = setInterval(() => socket.write("X-a: b\r\n"), 500);
		const started = Date.now();
		await new Promise((r) => socket.on("close", r));
		clearInterval(trickle);
		const elapsed = Date.now() - started;
		assert.ok(
			elapsed >= 4_000 && elapsed < 8_000,
			`closed after ${elapsed} ms`,
		);
	});
});
