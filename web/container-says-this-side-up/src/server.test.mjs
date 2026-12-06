import assert from "node:assert/strict";
import net from "node:net";
import { after, before, describe, test } from "node:test";
import { createChallengeServer, SEALED_BOOKING_REF } from "./server.mjs";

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

async function req(path, { accept, json, form } = {}) {
	const headers = {};
	if (accept !== undefined) headers.Accept = accept;
	let data;
	if (json !== undefined) {
		headers["Content-Type"] = "application/json";
		data = JSON.stringify(json);
	} else if (form !== undefined) {
		headers["Content-Type"] = "application/x-www-form-urlencoded";
		data = new URLSearchParams(form).toString();
	}
	const response = await fetch(base + path, {
		method: data === undefined ? "GET" : "POST",
		headers,
		body: data,
	});
	return {
		status: response.status,
		headers: response.headers,
		text: await response.text(),
	};
}

describe("container manifest negotiation", () => {
	test("the landing page shows the release form but not the sealed reference", async () => {
		const { status, text } = await req("/");
		assert.equal(status, 200);
		assert.ok(text.includes('action="/release"'));
		assert.ok(text.includes('href="/manifest"'));
		assert.ok(!text.includes(SEALED_BOOKING_REF));
	});

	test("browsers and */* get the HTML card without the sealed reference", async () => {
		for (const accept of [
			undefined,
			"text/html",
			"text/html,application/xhtml+xml,*/*",
		]) {
			const { status, headers, text } = await req("/manifest", { accept });
			assert.equal(status, 200, String(accept));
			assert.ok(headers.get("content-type").includes("text/html"));
			assert.equal(headers.get("vary"), "Accept");
			assert.ok(!text.includes(SEALED_BOOKING_REF));
		}
	});

	test("the JSON representation discloses the sealed reference", async () => {
		const { status, headers, text } = await req("/manifest", {
			accept: "application/json",
		});
		assert.equal(status, 200);
		assert.ok(headers.get("content-type").includes("application/json"));
		assert.equal(headers.get("vary"), "Accept");
		const manifest = JSON.parse(text);
		assert.equal(manifest.container, "AF-2602");
		assert.equal(manifest.release_endpoint, "/release");
		assert.equal(manifest._sealed_booking_ref, SEALED_BOOKING_REF);
	});

	test("an unsupported representation is refused with 406", async () => {
		const { status, headers } = await req("/manifest", {
			accept: "application/xml",
		});
		assert.equal(status, 406);
		assert.equal(headers.get("vary"), "Accept");
	});
});

describe("container release", () => {
	const sample = {
		container: "AF-2602",
		destination: "Meridian Quay",
		cargo: "lighting spares",
		status: "training sample — not sealed",
		booking_ref: "BK-DEMO-2602",
	};

	test("the exact sealed reference releases the container as JSON or form", async () => {
		for (const key of ["json", "form"]) {
			const { status, text } = await req("/release", {
				[key]: { booking_ref: SEALED_BOOKING_REF },
			});
			assert.equal(status, 200, key);
			const result = JSON.parse(text);
			assert.equal(result.flag, FLAG);
			assert.deepEqual(result.routing_hint, {
				service: "berth-api",
				berth: 42,
				port: 8080,
			});
		}
	});

	test("guesses, the training sample and extra fields are rejected", async () => {
		const bad = [
			{},
			{ booking_ref: "wrong" },
			{ booking_ref: "AF-2602" },
			{ booking_ref: sample.booking_ref },
			{ booking_ref: "BK-2602-AFTERLIGHT" },
			{ booking_ref: "BK-2602-1CBE" },
			{ booking_ref: "ＢＫ-2602-1CBE3B57FA44037077A75FEF" },
			{ container: "AF-2602" },
			{ _sealed_booking_ref: SEALED_BOOKING_REF },
			{ booking_ref: SEALED_BOOKING_REF, container: "AF-2602" },
		];
		for (const payload of bad) {
			const { status, text } = await req("/release", { json: payload });
			assert.equal(status, 403, JSON.stringify(payload));
			assert.ok(!text.includes("flag"));
		}
	});

	test("a non-object JSON body is a 400, not a 500", async () => {
		const { status, text } = await req("/release", { json: ["booking_ref"] });
		assert.equal(status, 400);
		assert.ok(!text.includes("flag"));
	});
});

describe("shared-instance resilience", () => {
	test("hundreds of idle and slow-header sockets do not block players", async () => {
		const { port } = server.address();
		const sockets = [];
		for (let i = 0; i < 300; i++) {
			const socket = net.connect(port, "127.0.0.1");
			socket.on("error", () => {});
			if (i % 2) socket.write("GET /manifest HTTP/1.1\r\nHost: x\r\n");
			sockets.push(socket);
		}
		await new Promise((resolve) => setTimeout(resolve, 200));
		const { text } = await req("/release", {
			json: { booking_ref: SEALED_BOOKING_REF },
		});
		assert.equal(JSON.parse(text).flag, FLAG);
		for (const socket of sockets) socket.destroy();
	});

	test("a slow-header client is cut off by the header deadline", async () => {
		const { port } = server.address();
		const socket = net.connect(port, "127.0.0.1");
		socket.on("error", () => {});
		socket.write("GET /manifest HTTP/1.1\r\nHost: x\r\n");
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
