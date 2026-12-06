import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import net from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, before, describe, test } from "node:test";
import {
	createWebServer,
	legacyProfileAlias,
	stageTokenFor,
} from "./server.mjs";

const KEY = "test-key-123";
const RECORD = "BR42-A13428DC7E9AAD8EFBFAB5D1";
let upstream;
let upstreamBase;
let web;
let base;
let uploadRoot;

before(async () => {
	// A tiny upstream the /preview SSRF can proxy to, standing in for api:9000.
	upstream = (await import("node:http")).createServer((req, res) => {
		if (req.url === "/echo") {
			res.writeHead(202, { "Content-Type": "application/json" });
			res.end('{"ok":true,"path":"/echo"}');
		} else {
			res.writeHead(200, { "Content-Type": "text/plain" });
			res.end("upstream-health-ok");
		}
	});
	await new Promise((r) => upstream.listen(0, "127.0.0.1", r));
	upstreamBase = `http://127.0.0.1:${upstream.address().port}`;

	uploadRoot = mkdtempSync(path.join(tmpdir(), "pa-uploads-"));
	web = createWebServer({
		signingKey: KEY,
		releaseRecord: RECORD,
		uploadRoot,
		internalApiUrl: upstreamBase,
		internalSelfUrl: "http://web:8080",
		log: () => {},
	});
	await new Promise((r) => web.listen(0, "127.0.0.1", r));
	base = `http://127.0.0.1:${web.address().port}`;
});

after(() => {
	for (const s of [web, upstream]) {
		s.closeAllConnections();
		s.close();
	}
	rmSync(uploadRoot, { recursive: true, force: true });
});

describe("cross-language byte-compat (HMAC matches Python json.dumps)", () => {
	test("canonical staging token matches Python reference vectors", () => {
		const nonce = "0123456789abcdef0123456789abcdef";
		assert.equal(
			stageTokenFor(KEY, {
				cargo: "SIT-TRAINING-CONTAINER",
				destination: "BRANI_GATE_04",
				profile: "standard%2elabel",
				nonce,
			}),
			"cea5609fa3bb3c7b0c425eedfe4a3a56f455648a6d4ad190ebcc2abbb62f8e99",
		);
		assert.equal(
			stageTokenFor(KEY, {
				cargo: "c",
				destination: "d",
				profile: "%252e%252e%252fetc",
				nonce,
			}),
			"ff49bb546c96a088305176737416a55f18d304d48c0803abde35278ee414da46",
		);
		assert.equal(
			stageTokenFor(KEY, {
				cargo: "café",
				destination: "dü",
				profile: "standard%2elabel",
				nonce,
			}),
			"70880a4d5cd1c6c192f922706a666cc02303e57d7cfe99bb3c6bb753f1b041a2",
		);
	});

	test("profile alias encodes only dot, slash, backslash", () => {
		assert.equal(legacyProfileAlias("standard.label"), "standard%2elabel");
		assert.equal(legacyProfileAlias("../a\\b"), "%2e%2e%2fa%5cb");
		assert.equal(legacyProfileAlias("%252e%252e"), "%252e%252e");
	});
});

async function stage(payload, { json = true, record = RECORD } = {}) {
	const headers = {};
	let body;
	if (json) {
		headers["Content-Type"] = "application/json";
		body = JSON.stringify({ ...payload, release_record: record });
	} else {
		headers["Content-Type"] = "application/x-www-form-urlencoded";
		body = new URLSearchParams({
			manifest: JSON.stringify(payload),
			release_record: record,
		}).toString();
	}
	const r = await fetch(`${base}/manifest/preview`, {
		method: "POST",
		headers,
		body,
	});
	return { status: r.status, body: await r.json() };
}

describe("manifest staging", () => {
	const good = {
		cargo: "SIT-TRAINING",
		destination: "BRANI_GATE_04",
		profile: "standard.label",
	};

	test("missing release record is rejected", async () => {
		const r = await stage(good, { record: "wrong" });
		assert.equal(r.status, 403);
		assert.equal(r.body.error, "Berth Control release record required");
	});

	test("a staged manifest is retrievable, signed, and alias-encoded", async () => {
		const r = await stage(good);
		assert.equal(r.status, 201);
		assert.match(r.body.manifest_id, /^[0-9a-f]{16}$/);
		assert.equal(
			r.body.internal_manifest_url,
			`http://web:8080/uploads/${r.body.manifest_id}.json`,
		);

		const stored = await (await fetch(`${base}${r.body.public_path}`)).json();
		assert.equal(stored.profile, "standard%2elabel");
		assert.equal(stored._staged_by, "manifest-desk");
		assert.match(stored._stage_nonce, /^[0-9a-f]{32}$/);
		// Token must verify against the canonical payload over the stored fields.
		assert.equal(
			stored._stage_token,
			stageTokenFor(KEY, {
				cargo: stored.cargo,
				destination: stored.destination,
				profile: stored.profile,
				nonce: stored._stage_nonce,
			}),
		);
	});

	test("a double-encoded traversal profile survives staging unchanged", async () => {
		const r = await stage({
			...good,
			profile: "%252e%252e%252f%252e%252e%252fproc%252fself%252fenviron",
		});
		assert.equal(r.status, 201);
		const stored = await (await fetch(`${base}${r.body.public_path}`)).json();
		assert.equal(
			stored.profile,
			"%252e%252e%252f%252e%252e%252fproc%252fself%252fenviron",
		);
	});

	test("missing fields and non-string cargo are rejected", async () => {
		assert.equal((await stage({ cargo: "x", destination: "y" })).status, 400);
		assert.equal(
			(await stage({ cargo: 1, destination: "y", profile: "p" })).status,
			400,
		);
	});

	test("form encoding works too", async () => {
		assert.equal((await stage(good, { json: false })).status, 201);
	});
});

describe("preview SSRF proxy", () => {
	test("non-http schemes are rejected", async () => {
		const r = await fetch(
			`${base}/preview?url=${encodeURIComponent("file:///etc/passwd")}`,
		);
		assert.equal(r.status, 400);
	});

	test("it proxies the upstream status and body (the internal-api pivot)", async () => {
		const r = await fetch(
			`${base}/preview?url=${encodeURIComponent(`${upstreamBase}/echo`)}`,
		);
		assert.equal(r.status, 202);
		assert.equal(r.headers.get("x-preview-status"), "202");
		assert.deepEqual(await r.json(), { ok: true, path: "/echo" });
	});
});

describe("health", () => {
	test("reports public ok and the internal api state", async () => {
		const r = await (await fetch(`${base}/health`)).json();
		assert.equal(r.public, "ok");
		assert.equal(r.internal, "upstream-health-ok");
	});
});

describe("shared-instance resilience", () => {
	test("hundreds of idle and slow-header sockets do not block players", async () => {
		const { port } = web.address();
		const sockets = [];
		for (let i = 0; i < 300; i++) {
			const socket = net.connect(port, "127.0.0.1");
			socket.on("error", () => {});
			if (i % 2) socket.write("GET / HTTP/1.1\r\nHost: x\r\n");
			sockets.push(socket);
		}
		await new Promise((r) => setTimeout(r, 200));
		const r = await stage({
			cargo: "SIT-TRAINING",
			destination: "BRANI_GATE_04",
			profile: "standard.label",
		});
		assert.equal(r.status, 201);
		for (const socket of sockets) socket.destroy();
	});

	test("a slow-header client is cut off by the header deadline", async () => {
		const { port } = web.address();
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
