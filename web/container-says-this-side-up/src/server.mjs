import { timingSafeEqual } from "node:crypto";
import http from "node:http";

export const SLUG = "container_says_this_side_up";

// Opaque sealed reference. Not a secret in itself: the whole point is that the
// JSON representation of the manifest discloses it while the HTML card hides it.
export const SEALED_BOOKING_REF = "BK-2602-1CBE3B57FA44037077A75FEF";

const MAX_BODY_BYTES = 64 * 1024;

const LANDING_HTML = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Afterlight | Container AF-2602</title>
<style>body{margin:0;background:#0b1623;color:#e6edf3;font:16px system-ui,sans-serif}main{max-width:850px;margin:5vh auto;padding:24px}header{letter-spacing:.2em;text-transform:uppercase;color:#77c6ca;font-weight:700}h1{font-size:2.6rem;margin:.35em 0}h2{margin-top:0}p{line-height:1.5;color:#b6c4d1}.card{background:#142638;border:1px solid #345063;border-radius:12px;padding:28px;margin:22px 0}.tag{font-size:.75rem;color:#9fdccf;letter-spacing:.12em;text-transform:uppercase}a{color:#76d4df}label{display:block;margin:18px 0 8px}input{padding:12px;border:1px solid #5c7789;border-radius:5px;background:#0b1623;color:white;min-width:270px}button{display:block;margin-top:14px;padding:12px 22px;border:0;border-radius:5px;background:#8dd9c8;color:#102331;font-weight:700;cursor:pointer}</style>
<main><header>Afterlight / Port operations</header><h1>Container desk</h1><p>Shipment preview for the night shift.</p>
<section class="card"><div class="tag">Inbound container</div><h2>AF-2602</h2><p>Lighting spares &nbsp;&bull;&nbsp; Meridian Quay</p><p><a href="/manifest">Open manifest preview</a> &middot; Other representations are available for system integrations.</p></section>
<section class="card"><div class="tag">Release control</div><h2>Release this container</h2><p>Enter the sealed booking reference from the manifest.</p>
<form action="/release" method="post"><label for="booking_ref">Booking reference</label><input id="booking_ref" name="booking_ref" autocomplete="off" required><button type="submit">Release container</button></form></section></main></html>`;

const MANIFEST_HTML = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AF-2602 manifest</title>
<style>body{margin:0;background:#0b1623;color:#e6edf3;font:16px system-ui,sans-serif}main{max-width:780px;margin:6vh auto;padding:24px}header{letter-spacing:.2em;text-transform:uppercase;color:#77c6ca;font-weight:700}section{background:#142638;border:1px solid #345063;border-radius:12px;padding:28px;margin:22px 0}dt{color:#8dd9c8;margin-top:18px;text-transform:uppercase;font-size:.78rem;letter-spacing:.1em}dd{font-size:1.3rem;margin:4px 0 16px}p{color:#b6c4d1;line-height:1.5}a{color:#76d4df}</style>
<main><header>Afterlight / Port operations</header><h1>Manifest AF-2602</h1><section><dl><dt>Destination</dt><dd>Meridian Quay</dd><dt>Cargo</dt><dd>Lighting spares</dd></dl><p>Preview view: operational fields are omitted. This resource also has a JSON representation.</p></section><p><a href="/">Return to the port desk</a></p></main></html>`;

const MANIFEST = {
	container: "AF-2602",
	destination: "Meridian Quay",
	cargo: "lighting spares",
	release_endpoint: "/release",
	_sealed_booking_ref: SEALED_BOOKING_REF,
};

const MANIFEST_HEADERS = {
	Vary: "Accept",
	Link: '</manifest>; rel="alternate"; type="application/json"',
};

/** Serialize like Python's json.dumps default (", " and ": "), which the writeup quotes. */
export function pyJson(value) {
	if (value === null || typeof value !== "object") return JSON.stringify(value);
	if (Array.isArray(value)) return `[${value.map(pyJson).join(", ")}]`;
	const fields = Object.entries(value).map(
		([key, item]) => `${JSON.stringify(key)}: ${pyJson(item)}`,
	);
	return `{${fields.join(", ")}}`;
}

function send(res, status, body, type, headers = {}) {
	const payload = Buffer.from(body);
	res.writeHead(status, {
		"Content-Type": type,
		"Content-Length": payload.length,
		"X-Content-Type-Options": "nosniff",
		...headers,
	});
	res.end(payload);
}

function sendJson(res, status, value, headers) {
	send(res, status, pyJson(value), "application/json; charset=utf-8", headers);
}

function sendText(res, status, text, headers) {
	send(res, status, text, "text/plain; charset=utf-8", headers);
}

function sendHtml(res, status, html, headers) {
	send(res, status, html, "text/html; charset=utf-8", headers);
}

function getRoute(path, req, res) {
	if (path === "/") return sendHtml(res, 200, LANDING_HTML);
	if (path === "/health")
		return sendJson(res, 200, { status: "ok", challenge: SLUG });
	if (path === "/manifest") {
		const accept = (req.headers.accept ?? "text/html").toLowerCase();
		if (accept.includes("application/json"))
			return sendJson(res, 200, MANIFEST, MANIFEST_HEADERS);
		if (accept.includes("text/html") || accept.includes("*/*"))
			return sendHtml(res, 200, MANIFEST_HTML, MANIFEST_HEADERS);
		return sendText(
			res,
			406,
			"Only text/html and application/json representations are available.",
			MANIFEST_HEADERS,
		);
	}
	return sendText(res, 404, "not found");
}

/** Parse a request body as JSON object or urlencoded form, mirroring the Python handler. */
function parseBody(buffer, contentType) {
	const text = buffer.toString("utf8");
	if ((contentType ?? "").toLowerCase().includes("json")) {
		if (!text) return {};
		const value = JSON.parse(text);
		if (value === null || typeof value !== "object" || Array.isArray(value))
			throw new Error("JSON body must be an object");
		return value;
	}
	const params = new URLSearchParams(text);
	const data = {};
	for (const key of params.keys()) data[key] = params.getAll(key).at(-1);
	return data;
}

function isAscii(value) {
	for (let i = 0; i < value.length; i++) {
		if (value.charCodeAt(i) > 127) return false;
	}
	return true;
}

function isSealed(value) {
	if (typeof value !== "string") return false;
	// ascii-only, like Python's str.isascii(), then a constant-time compare.
	if (!isAscii(value)) return false;
	const a = Buffer.from(value);
	const b = Buffer.from(SEALED_BOOKING_REF);
	return a.length === b.length && timingSafeEqual(a, b);
}

function release(buffer, req, res, flag) {
	let data;
	try {
		data = parseBody(buffer, req.headers["content-type"]);
	} catch {
		return sendJson(res, 400, { error: "invalid request body" });
	}
	const keys = Object.keys(data);
	const good =
		keys.length === 1 &&
		keys[0] === "booking_ref" &&
		isSealed(data.booking_ref);
	if (good)
		return sendJson(res, 200, {
			flag,
			routing_hint: { service: "berth-api", berth: 42, port: 8080 },
		});
	return sendJson(res, 403, { error: "sealed reference mismatch" });
}

function postRoute(path, buffer, req, res, flag) {
	if (path === "/release") return release(buffer, req, res, flag);
	return sendText(res, 404, "not found");
}

/**
 * Build the challenge server. Connections cost a few KB each and every request
 * has a hard deadline, so idle or slow-trickling clients cannot starve players.
 */
export function createChallengeServer({ flag, log = console.log }) {
	const server = http.createServer(
		{
			maxHeaderSize: 16 * 1024,
			headersTimeout: 5_000,
			requestTimeout: 10_000,
			connectionsCheckingInterval: 1_000,
		},
		(req, res) => {
			res.on("finish", () =>
				log(
					`[${SLUG}] ${req.socket.remoteAddress} "${req.method} ${req.url} HTTP/${req.httpVersion}" ${res.statusCode}`,
				),
			);
			const target = req.url.split("#", 1)[0];
			const queryAt = target.indexOf("?");
			const path = queryAt < 0 ? target : target.slice(0, queryAt);
			if (req.method === "GET" || req.method === "HEAD") {
				try {
					getRoute(path, req, res);
				} catch {
					if (!res.headersSent) sendText(res, 500, "internal error");
					else res.destroy();
				}
				return;
			}
			if (req.method !== "POST") {
				return sendText(res, 405, "method not allowed", {
					Allow: "GET, HEAD, POST",
				});
			}
			const chunks = [];
			let size = 0;
			let rejected = false;
			req.on("data", (chunk) => {
				if (rejected) return;
				size += chunk.length;
				if (size > MAX_BODY_BYTES) {
					rejected = true;
					sendText(res, 413, "request body is too large");
					req.destroy();
					return;
				}
				chunks.push(chunk);
			});
			req.on("end", () => {
				if (rejected) return;
				try {
					postRoute(path, Buffer.concat(chunks), req, res, flag);
				} catch {
					if (!res.headersSent) sendText(res, 500, "internal error");
					else res.destroy();
				}
			});
			req.on("error", () => {
				if (!res.headersSent) res.destroy();
			});
		},
	);
	server.keepAliveTimeout = 5_000;
	server.maxHeadersCount = 64;
	server.maxRequestsPerSocket = 100;
	server.maxConnections = 4_000;
	return server;
}
