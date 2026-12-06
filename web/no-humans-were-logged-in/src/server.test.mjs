import assert from "node:assert/strict";
import net from "node:net";
import { after, before, describe, test } from "node:test";
import {
	TARGET_REF,
	TARGET_REPLAY_TOKEN,
	TARGET_SNAPSHOT_ID,
	TARGET_SNAPSHOT_KEY,
	TARGET_TRACE,
} from "./data.mjs";
import { createChallengeServer } from "./server.mjs";

const FLAG = "QA_ONLY_FLAG";
const INCIDENT = "/api/incidents/by-code/MW-9001";
const REPLAY = {
	"X-Support-Replay": TARGET_REPLAY_TOKEN,
	"X-Replay-Trace": TARGET_TRACE,
	"X-Tenant-Slug": "merlion",
	"X-Act-As": "itan",
};
let server;
let base;
let cookie;

async function login(email, password) {
	return fetch(`${base}/login`, {
		method: "POST",
		body: new URLSearchParams({ email, password }),
		redirect: "manual",
	});
}

async function get(path, headers = {}, session = cookie) {
	const response = await fetch(base + path, {
		headers: session ? { Cookie: session, ...headers } : headers,
		redirect: "manual",
	});
	const text = await response.text();
	const json = response.headers.get("content-type") === "application/json";
	return {
		status: response.status,
		text,
		body: json ? JSON.parse(text) : null,
	};
}

before(async () => {
	server = createChallengeServer({
		flag: FLAG,
		secret: "qa-only-session-secret",
		log: () => {},
	});
	await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
	base = `http://127.0.0.1:${server.address().port}`;
	const response = await login("analyst@harbor.local", "harbor-view");
	assert.equal(response.status, 302);
	cookie = response.headers.get("set-cookie").split(";", 1)[0];
});

after(() => {
	server.closeAllConnections();
	server.close();
});

describe("support replay chain", () => {
	test("the audit export is the first source of the target reference", async () => {
		const tenant = await get("/api/audit/recent");
		assert.ok(tenant.body.meta.available_views.includes("export"));
		assert.equal(tenant.body.meta.export_url, "/api/audit/recent?view=export");
		assert.ok(!tenant.text.includes(TARGET_REF));
		const exported = await get("/api/audit/recent?view=export");
		const matching = exported.body.rows.filter((row) => row.ref === TARGET_REF);
		assert.equal(matching.length, 2);
		const snapshot = matching.find((row) => row.event === "snapshot_created");
		assert.ok(snapshot.details.includes(TARGET_SNAPSHOT_ID));
		assert.ok(snapshot.details.includes("human_admin=false"));
	});

	test("the ticket index does not skip the export correlation", async () => {
		const listing = await get("/api/tickets");
		assert.equal(listing.status, 200);
		assert.equal(listing.body.templates.by_ref, "/api/tickets/ref/{ref}");
		for (const secret of [
			TARGET_REF,
			TARGET_SNAPSHOT_ID,
			TARGET_SNAPSHOT_KEY,
		]) {
			assert.ok(!listing.text.includes(secret));
		}
		assert.equal((await get("/api/tickets/ref/MER-2026-00831")).status, 404);
		assert.equal((await get("/api/tickets/2207")).status, 404);
		const ticket = await get(`/api/tickets/ref/${TARGET_REF}`);
		assert.equal(ticket.body.ref, TARGET_REF);
		assert.ok(ticket.body.support.manifest.includes(TARGET_SNAPSHOT_KEY));
	});

	test("the manifest and fragments require the opaque key", async () => {
		const snapshot = `/api/snapshots/${TARGET_SNAPSHOT_ID}`;
		assert.equal((await get(`${snapshot}/manifest`)).status, 403);
		assert.equal((await get(`${snapshot}/manifest?kid=12d7`)).status, 403);
		assert.equal((await get("/api/snapshots/")).status, 404);
		const manifest = (
			await get(`${snapshot}/manifest?kid=${TARGET_SNAPSHOT_KEY}`)
		).body;
		assert.equal(manifest.ticket_ref, TARGET_REF);
		assert.equal(manifest.snapshot_id, TARGET_SNAPSHOT_ID);
		assert.deepEqual(manifest.fragments.map((part) => part.name).sort(), [
			"request",
			"storage",
			"ui",
		]);
		assert.equal((await get(`${snapshot}/fragments/request`)).status, 403);
		assert.equal(
			(await get(`${snapshot}/fragments/request?kid=12d7`)).status,
			403,
		);
	});

	test("the fragments mask X-Act-As and /company explains the handle", async () => {
		const fragments = `/api/snapshots/${TARGET_SNAPSHOT_ID}/fragments`;
		const key = `?kid=${TARGET_SNAPSHOT_KEY}`;
		const captured = (await get(`${fragments}/request${key}`)).body;
		const headers = Object.fromEntries(
			captured.headers.map((entry) => [entry.name, entry]),
		);
		assert.equal(captured.path, INCIDENT);
		assert.equal(headers["X-Act-As"].value, "i***");
		assert.equal(headers["X-Act-As"].masked, true);
		assert.equal(headers["X-Support-Replay"].value, TARGET_REPLAY_TOKEN);
		const ui = (await get(`${fragments}/ui${key}`)).body;
		assert.equal(ui.owner_hint.role, "Head of Trust and Safety");
		const company = (await get("/company", {}, null)).text;
		assert.equal(
			company.split("<td>Head of Trust and Safety</td>").length - 1,
			1,
		);
		assert.ok(company.includes("Iris Tan"));
		assert.ok(company.includes("first initial + family name"));
		assert.ok(company.includes("Dev Patel becomes <code>dpatel</code>"));
	});

	test("partial or wrong replay context is rejected", async () => {
		const {
			"X-Replay-Trace": _t,
			"X-Tenant-Slug": _s,
			...noTraceOrSlug
		} = REPLAY;
		const { "X-Tenant-Slug": _slug, ...noSlug } = REPLAY;
		for (const headers of [
			{},
			{ "X-Act-As": "itan" },
			{ "X-Support-Replay": TARGET_REPLAY_TOKEN },
			noTraceOrSlug,
			noSlug,
			{ ...REPLAY, "X-Act-As": "dpatel" },
			{ ...REPLAY, "X-Act-As": "itoh" },
			{ ...REPLAY, "X-Act-As": "iteo" },
			{ ...REPLAY, "X-Act-As": "Itan" },
			{ ...REPLAY, "X-Tenant-Slug": "harbor" },
			{ ...REPLAY, "X-Replay-Trace": "tr_decoy00302" },
			{ ...REPLAY, "X-Support-Replay": "srp_v2_9001_f4c1e2_41d9" },
			{ ...REPLAY, "X-Support-Replay": "é" },
		]) {
			const answer = await get(INCIDENT, headers);
			assert.equal(answer.status, 403, JSON.stringify(headers));
			assert.ok(!answer.text.includes("incident_token"));
		}
		const wrongHandle = await get(INCIDENT, { ...REPLAY, "X-Act-As": "itoh" });
		assert.deepEqual(wrongHandle.body.mismatched_headers, ["X-Act-As"]);
		const wrongTrace = await get(INCIDENT, {
			...REPLAY,
			"X-Replay-Trace": "tr_decoy00302",
		});
		assert.deepEqual(wrongTrace.body.mismatched_headers, ["X-Replay-Trace"]);
		const incomplete = await get(INCIDENT, { "X-Act-As": "itan" });
		assert.equal(incomplete.text, '{"error":"replay context incomplete"}\n');
		assert.equal((await get("/api/incidents/9001", REPLAY)).status, 404);
		const accepted = await get(INCIDENT, REPLAY);
		assert.equal(accepted.status, 200);
		assert.equal(accepted.body.incident_token, FLAG);
	});

	test("the decoy snapshots fail the target correlation", async () => {
		const { rows } = (await get("/api/audit/recent?view=export")).body;
		const targetTrace = rows.find(
			(row) => row.ref === TARGET_REF && row.event === "snapshot_created",
		).trace_id;
		assert.ok(
			rows.some(
				(row) =>
					row.event === "incident_replay" &&
					row.ref === TARGET_REF &&
					row.trace_id === targetTrace,
			),
		);
		for (const [ref, fragment] of [
			["MER-2026-00845", "ui"],
			["ORC-2026-00302", "request"],
		]) {
			assert.ok(
				!rows.some((row) => row.event === "incident_replay" && row.ref === ref),
			);
			const ticket = (await get(`/api/tickets/ref/${ref}`)).body;
			const manifest = (await get(ticket.support.manifest)).body;
			assert.deepEqual(
				manifest.fragments.map((part) => part.name),
				[fragment],
			);
		}
	});

	test("an analyst session is required for the final replay", async () => {
		assert.equal((await get(INCIDENT, REPLAY, null)).status, 401);
		const forged = `${cookie.split(".")[0]}.AAAA`;
		assert.equal((await get(INCIDENT, REPLAY, forged)).status, 401);
	});

	test("only the analyst account can sign in", async () => {
		for (const [email, password] of [
			["iris.tan@merlion.local", "not-for-login"],
			["dev.patel@merlion.local", "disabled"],
			["nora.koh@harbor.local", "disabled"],
			["svc-snapshot@merlion.local", "disabled"],
			["dev.patel@merlion.local", ""],
			["analyst@harbor.local", "wrong"],
		]) {
			assert.equal((await login(email, password)).status, 403, email);
		}
	});

	test("capabilities are not sequential or short", () => {
		assert.match(TARGET_REF, /^MER-2026-[A-F0-9]{12}$/);
		assert.match(TARGET_SNAPSHOT_ID, /^snap-[a-f0-9]{20}$/);
		assert.match(TARGET_SNAPSHOT_KEY, /^k_[a-f0-9]{32}$/);
		assert.match(TARGET_REPLAY_TOKEN, /^srp_v3_[a-f0-9]{32}$/);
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
		assert.equal((await get(INCIDENT, REPLAY)).body.incident_token, FLAG);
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
