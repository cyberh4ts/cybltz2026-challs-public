import assert from "node:assert/strict";
import net from "node:net";
import { after, before, describe, test } from "node:test";
import { createChallengeServer, issueTicket } from "./server.mjs";

const FLAG = "QA_ONLY_FLAG";
const KEY = "qa-only-ticket-key";
let server;
let base;

before(async () => {
	server = createChallengeServer({
		flag: FLAG,
		signingKey: KEY,
		log: () => {},
	});
	await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
	base = `http://127.0.0.1:${server.address().port}`;
});

after(() => {
	server.closeAllConnections();
	server.close();
});

async function get(path) {
	const response = await fetch(base + path);
	return { status: response.status, text: await response.text() };
}

async function issue(lane) {
	const { status, text } = await get(`/issue?name=solver&lane=${lane}`);
	return { status, body: JSON.parse(text) };
}

async function gate(ticket) {
	const { status, text } = await get(
		`/gate?ticket=${encodeURIComponent(ticket)}`,
	);
	return { status, body: JSON.parse(text), text };
}

function signedLane(ticket) {
	const body = ticket.split(".", 1)[0];
	return JSON.parse(Buffer.from(body, "base64url").toString("utf8")).lane;
}

describe("queue tickets", () => {
	test("an ordinary visitor ticket is admitted without the flag", async () => {
		const issued = await issue("visitor");
		assert.equal(issued.status, 200);
		assert.equal(issued.body.kiosk_lane, "visitor");
		const answer = await gate(issued.body.ticket);
		assert.equal(answer.status, 200);
		assert.equal(
			answer.text,
			'{"name": "solver", "gate_lane": "visitor", "admitted": true}',
		);
	});

	test("literal and single-encoded slashes are refused", async () => {
		for (const lane of [
			"visitor/priority",
			"visitor%2fpriority",
			"visitor%2Fpriority",
		]) {
			const issued = await issue(lane);
			assert.equal(issued.status, 400, lane);
			assert.ok(!("ticket" in issued.body));
		}
	});

	test("the retired express lane is signed but not admitted", async () => {
		const lanes = JSON.parse((await get("/lanes")).text);
		assert.equal(lanes["visitor/express"], "retired");
		const issued = await issue("visitor%252fexpress");
		assert.equal(issued.body.kiosk_lane, "visitor%2fexpress");
		const answer = await gate(issued.body.ticket);
		assert.equal(answer.body.gate_lane, "visitor/express");
		assert.equal(answer.body.admitted, false);
		assert.ok(!answer.text.includes(FLAG));
	});

	test("a double-encoded slash survives signing and is decoded at the gate", async () => {
		for (const [lane, signed] of [
			["visitor%252fpriority", "visitor%2fpriority"],
			["visitor%252Fpriority", "visitor%2Fpriority"],
		]) {
			const issued = await issue(lane);
			assert.equal(issued.status, 200);
			assert.equal(issued.body.kiosk_lane, signed);
			assert.equal(signedLane(issued.body.ticket), signed);
			const answer = await gate(issued.body.ticket);
			assert.equal(
				answer.text,
				`{"name": "solver", "gate_lane": "visitor/priority", "admitted": true, "flag": "${FLAG}"}`,
			);
		}
	});

	test("forged or re-signed tickets are rejected", async () => {
		const { ticket } = (await issue("visitor")).body;
		const [body, signature] = ticket.split(".");
		const forged = Buffer.from(
			JSON.stringify({ name: "solver", lane: "visitor/priority" }),
		).toString("base64url");
		const changed = (signature[0] === "A" ? "B" : "A") + signature.slice(1);
		for (const bad of [
			`${forged}.${signature}`,
			`${body}.${changed}`,
			issueTicket("guessed-key", { name: "x", lane: "visitor/priority" }),
			body,
			"",
		]) {
			const answer = await gate(bad);
			assert.equal(answer.status, 400);
			assert.equal(answer.text, '{"error": "invalid ticket"}');
		}
	});

	test("the landing page hints at normalization without the answer", async () => {
		const { status, text } = await get("/");
		assert.equal(status, 200);
		assert.ok(text.includes("normalizes the saved label"));
		assert.ok(!text.includes("%25") && !text.includes(FLAG));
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
		const issued = await issue("visitor%252fpriority");
		assert.equal((await gate(issued.body.ticket)).body.flag, FLAG);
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
