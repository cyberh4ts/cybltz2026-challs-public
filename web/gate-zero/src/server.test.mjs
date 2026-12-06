import assert from "node:assert/strict";
import net from "node:net";
import { after, before, describe, test } from "node:test";
import { createChallengeServer } from "./server.mjs";

const FLAG = "QA_ONLY_FLAG";
let server;
let base;

before(async () => {
	server = createChallengeServer({ flag: FLAG, log: () => {} });
	await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
	base = `http://127.0.0.1:${server.address().port}`;
});

after(() => {
	server.closeAllConnections();
	server.close();
});

async function request(path, { method = "GET", headers = {}, body } = {}) {
	const response = await fetch(base + path, { method, headers, body });
	return { status: response.status, text: await response.text() };
}

function dispatch(body, contentType = "application/json") {
	return request("/dispatch", {
		method: "POST",
		headers: { "Content-Type": contentType },
		body,
	});
}

describe("archive", () => {
	test("the retired archive is visible but rejected", async () => {
		const worker = await request("/sw.js");
		assert.equal(worker.status, 200);
		assert.ok(worker.text.includes("/archive/flight-prior.json"));
		const { status, text } = await request("/archive/flight-prior.json");
		assert.equal(status, 200);
		assert.equal(
			text,
			'{"flight": "AL2602", "gate": "T0-08", "status": "retired", "superseded_by": "/archive/flight.json", "proof": "offline-cache-remembers-T0-08"}',
		);
		const prior = JSON.parse(text);
		const answer = await dispatch(JSON.stringify({ proof: prior.proof }));
		assert.equal(answer.status, 403);
		assert.equal(answer.text, '{"error": "dispatch proof rejected"}');
	});

	test("the replacement archive is accepted as JSON or form data", async () => {
		const { status, text } = await request("/archive/flight.json");
		assert.equal(status, 200);
		const current = JSON.parse(text);
		assert.equal(current.status, "last-synced");
		for (const [body, type] of [
			[JSON.stringify({ proof: current.proof }), "application/json"],
			[`proof=${current.proof}`, "application/x-www-form-urlencoded"],
		]) {
			const answer = await dispatch(body, type);
			assert.equal(answer.status, 200);
			assert.equal(answer.text, `{"flag": "${FLAG}"}`);
		}
	});

	test("malformed and oversized submissions are refused without the flag", async () => {
		for (const [body, expected] of [
			["{nope", 400],
			["[]", 400],
			["", 403],
			[JSON.stringify({ proof: "x".repeat(70_000) }), 413],
		]) {
			const answer = await dispatch(body);
			assert.equal(answer.status, expected);
			assert.ok(!answer.text.includes(FLAG));
		}
	});
});

describe("shared-instance resilience", () => {
	test("hundreds of idle and slow-header sockets do not block players", async () => {
		const { port } = server.address();
		const sockets = [];
		for (let i = 0; i < 300; i++) {
			const socket = net.connect(port, "127.0.0.1");
			socket.on("error", () => {});
			if (i % 2) socket.write("GET / HTTP/1.1\r\nHost: x\r\n");
			sockets.push(socket);
		}
		await new Promise((resolve) => setTimeout(resolve, 200));
		const answer = await dispatch(
			JSON.stringify({ proof: "offline-cache-remembers-T0-00" }),
		);
		assert.equal(answer.status, 200);
		for (const socket of sockets) socket.destroy();
	});

	test("a slow-header client is cut off by the header deadline", async () => {
		const { port } = server.address();
		const socket = net.connect(port, "127.0.0.1");
		socket.on("error", () => {});
		socket.write("GET / HTTP/1.1\r\nHost: x\r\n");
		const trickle = setInterval(() => socket.write("X-a: b\r\n"), 500);
		const started = Date.now();
		await new Promise((resolve) => socket.on("close", resolve));
		clearInterval(trickle);
		const elapsed = Date.now() - started;
		assert.ok(
			elapsed >= 4_000 && elapsed < 8_000,
			`closed after ${elapsed} ms`,
		);
	});
});
