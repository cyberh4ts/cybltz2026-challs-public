import { timingSafeEqual } from "node:crypto";
import http from "node:http";

export const SLUG = "berth_control";

const MAX_BODY_BYTES = 64 * 1024;
const MAX_IMPORT_BYTES = 4096;
const MAX_REDIRECTS = 3;
const IMPORT_TIMEOUT_MS = 3_000;

// The sealed booking reference from Container Says This Side Up (Part 1). The
// import endpoint treats it as a capability; a player carries it over.
export const BOOKING_REF = "BK-2602-1CBE3B57FA44037077A75FEF";

const DESK_HTML = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Afterlight | Berth Control</title>
<style>body{margin:0;background:#0b1623;color:#e6edf3;font:16px system-ui,sans-serif}main{max-width:850px;margin:5vh auto;padding:24px}header{letter-spacing:.2em;text-transform:uppercase;color:#77c6ca;font-weight:700}h1{font-size:2.6rem;margin:.35em 0}h2{margin-top:0}.card{background:#142638;border:1px solid #345063;border-radius:12px;padding:28px;margin:22px 0}p{line-height:1.5;color:#b6c4d1}code{color:#8dd9c8}a{color:#76d4df}label{display:block;margin:16px 0 7px}input{padding:12px;border:1px solid #5c7789;border-radius:5px;background:#0b1623;color:white;min-width:330px}button{display:block;margin-top:14px;padding:12px 22px;border:0;border-radius:5px;background:#8dd9c8;color:#102331;font-weight:700}</style>
<main><header>Afterlight / Port operations</header><h1>Berth Control</h1><p>Staging importer for night-shift berth manifests.</p>
<section class="card"><h2>Import by reference</h2><p>Use <code>GET /import?src=...</code>. Only initial URLs at <code>public.afterlight.local:8080</code> are approved. Supply the sealed booking reference from Container Says This Side Up in the <code>X-Booking-Ref</code> request header.</p><p>Internal berth records use <code>/berths/&lt;number&gt;</code> on service port 8080. A public training sample is available at <code>http://public.afterlight.local:8080/sample</code>.</p></section>
<section class="card"><h2>Claim a release record</h2><p>When a berth import yields a release record, submit it here.</p><form action="/claim" method="post"><label for="release_record">Release record</label><input id="release_record" name="release_record" required><button type="submit">Claim berth</button></form></section></main></html>`;

/** Serialize like Python's json.dumps default (", " and ": "). */
export function pyJson(value) {
	if (value === null || typeof value !== "object") return JSON.stringify(value);
	if (Array.isArray(value)) return `[${value.map(pyJson).join(", ")}]`;
	return `{${Object.entries(value)
		.map(([key, item]) => `${JSON.stringify(key)}: ${pyJson(item)}`)
		.join(", ")}}`;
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

function isAscii(value) {
	for (let i = 0; i < value.length; i++) {
		if (value.charCodeAt(i) > 127) return false;
	}
	return true;
}

function constantTimeEquals(value, expected) {
	if (typeof value !== "string" || !isAscii(value)) return false;
	const a = Buffer.from(value);
	const b = Buffer.from(expected);
	return a.length === b.length && timingSafeEqual(a, b);
}

/**
 * Parse a URL the way the importer checks it. Reject percent-encoding in the
 * authority: Node's URL decodes `%2e` in a host (Python's urlparse does not),
 * so a raw `%` in the authority would otherwise smuggle a different host past
 * the allow-list.
 */
function parseUrl(raw) {
	if (typeof raw !== "string" || raw.length > 2048) return null;
	const authority = /^[a-zA-Z][a-zA-Z0-9+.-]*:\/\/([^/?#]*)/.exec(raw);
	if (authority?.[1].includes("%")) return null;
	try {
		return new URL(raw);
	} catch {
		return null;
	}
}

function isCleanHttp(url) {
	return (
		url !== null &&
		url.protocol === "http:" &&
		url.port === "8080" &&
		url.username === "" &&
		url.password === "" &&
		url.hash === ""
	);
}

function isPublicSource(raw) {
	const url = parseUrl(raw);
	return isCleanHttp(url) && url.hostname === "public.afterlight.local";
}

function isAllowedRedirectTarget(raw) {
	const url = parseUrl(raw);
	return (
		isCleanHttp(url) &&
		(url.hostname === "public.afterlight.local" || url.hostname === "berth-api")
	);
}

/**
 * Follow an import URL. The deliberate flaw: only the initial URL is checked by
 * the caller; here we follow 30x responses without re-validating the next hop,
 * exactly like urllib's redirect handler. Bounded to MAX_REDIRECTS so a loop
 * cannot run forever.
 */
async function fetchImport(startUrl, resolveUrl) {
	let url = startUrl;
	for (let hop = 0; hop <= MAX_REDIRECTS; hop++) {
		const controller = new AbortController();
		const timer = setTimeout(() => controller.abort(), IMPORT_TIMEOUT_MS);
		let response;
		try {
			response = await fetch(resolveUrl(url), {
				redirect: "manual",
				signal: controller.signal,
				headers: { Accept: "application/json" },
			});
		} finally {
			clearTimeout(timer);
		}
		if (response.status >= 300 && response.status < 400) {
			const location = response.headers.get("location");
			if (!location) throw new Error("redirect without location");
			url = new URL(location, url).toString();
			continue;
		}
		if (response.status >= 400)
			throw new Error(`upstream status ${response.status}`);
		const contentType = (response.headers.get("content-type") ?? "")
			.split(";", 1)[0]
			.trim();
		if (contentType !== "application/json")
			throw new Error("import is not JSON");
		const text = await response.text();
		if (Buffer.byteLength(text) > MAX_IMPORT_BYTES)
			throw new Error("import is too large");
		const result = JSON.parse(text);
		if (result === null || typeof result !== "object" || Array.isArray(result))
			throw new Error("import is not an object");
		return { result, finalUrl: url };
	}
	throw new Error("too many redirects");
}

async function handleImport(url, req, res, { resolveUrl }) {
	const supplied = req.headers["x-booking-ref"] ?? "";
	if (
		!constantTimeEquals(
			Array.isArray(supplied) ? supplied[0] : supplied,
			BOOKING_REF,
		)
	) {
		return sendJson(res, 403, { error: "sealed booking reference required" });
	}
	const src = url.searchParams.get("src") ?? "";
	if (!isPublicSource(src)) {
		return sendJson(res, 400, {
			error: "only public staging URLs are accepted",
		});
	}
	try {
		const { result, finalUrl } = await fetchImport(src, resolveUrl);
		return sendJson(res, 200, result, { "X-Imported-From": finalUrl });
	} catch (error) {
		return sendJson(res, 502, {
			error: "import failed",
			detail: String(error.message).slice(0, 120),
		});
	}
}

function handleRedirect(url, res) {
	const target = url.searchParams.get("next") ?? "";
	if (!isAllowedRedirectTarget(target)) {
		return sendJson(res, 400, { error: "redirect destination unavailable" });
	}
	send(res, 302, "", "text/plain; charset=utf-8", {
		Location: target,
		"Cache-Control": "no-store",
	});
}

function handleClaim(body, contentType, res, releaseRecord, flag) {
	let data;
	try {
		data = parseFormOrJson(body, contentType);
	} catch {
		return sendJson(res, 400, { error: "invalid request body" });
	}
	const keys = Object.keys(data);
	const good =
		keys.length === 1 &&
		keys[0] === "release_record" &&
		constantTimeEquals(data.release_record, releaseRecord);
	return good
		? sendJson(res, 200, { flag })
		: sendJson(res, 403, { error: "release record rejected" });
}

function parseFormOrJson(buffer, contentType) {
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

function readBody(req) {
	return new Promise((resolve, reject) => {
		const chunks = [];
		let size = 0;
		req.on("data", (chunk) => {
			size += chunk.length;
			if (size > MAX_BODY_BYTES) {
				reject(new Error("too large"));
				req.destroy();
				return;
			}
			chunks.push(chunk);
		});
		req.on("end", () => resolve(Buffer.concat(chunks)));
		req.on("error", reject);
	});
}

async function route(req, res, options) {
	const target = req.url.split("#", 1)[0];
	const url = new URL(target, "http://localhost");
	const path = url.pathname;

	if (req.method === "GET" || req.method === "HEAD") {
		if (path === "/")
			return send(res, 200, DESK_HTML, "text/html; charset=utf-8");
		if (path === "/health")
			return sendJson(res, 200, { status: "ok", challenge: SLUG });
		if (path === "/sample") {
			return sendJson(res, 200, {
				berth: 42,
				shift: "night",
				release_record: "BR42-PUBLIC-SAMPLE",
				claim_endpoint: "/claim",
				trust: "public",
				record_status: "training",
			});
		}
		if (path === "/loop") {
			return send(res, 302, "", "text/plain; charset=utf-8", {
				Location: "http://public.afterlight.local:8080/loop",
			});
		}
		if (path === "/redirect") return handleRedirect(url, res);
		if (path === "/import") return handleImport(url, req, res, options);
		return sendText(res, 404, "not found");
	}

	if (req.method === "POST") {
		if (path !== "/claim") return sendText(res, 404, "not found");
		let body;
		try {
			body = await readBody(req);
		} catch {
			return sendText(res, 413, "request body is too large");
		}
		return handleClaim(
			body,
			req.headers["content-type"],
			res,
			options.releaseRecord,
			options.flag,
		);
	}
	return sendText(res, 405, "method not allowed", { Allow: "GET, HEAD, POST" });
}

function withDeadlines(server) {
	server.keepAliveTimeout = 5_000;
	server.headersTimeout = 5_000;
	server.requestTimeout = 10_000;
	server.maxHeadersCount = 64;
	server.maxRequestsPerSocket = 100;
	server.maxConnections = 4_000;
	return server;
}

/**
 * Build the Berth Control desk. Idle or slow-trickling clients cannot starve
 * players: every connection has hard header/request deadlines and costs a few
 * KB rather than a worker thread.
 */
export function createChallengeServer({
	flag,
	releaseRecord,
	resolveUrl = (url) => url,
	log = console.log,
}) {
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
			route(req, res, { flag, releaseRecord, resolveUrl }).catch(() => {
				if (!res.headersSent) sendText(res, 500, "internal error");
				else res.destroy();
			});
		},
	);
	return withDeadlines(server);
}

/** The internal-only berth API reached through the open redirect. */
export function createBerthApiServer({ releaseRecord, log = console.log }) {
	const server = http.createServer((req, res) => {
		res.on("finish", () =>
			log(
				`[berth_api] ${req.socket.remoteAddress} "${req.method} ${req.url}" ${res.statusCode}`,
			),
		);
		const path = req.url.split("?", 1)[0].split("#", 1)[0];
		if (path === "/health") return sendJson(res, 200, { status: "ok" });
		if (path === "/berths/42") {
			return sendJson(res, 200, {
				berth: 42,
				shift: "night",
				release_record: releaseRecord,
				claim_endpoint: "/claim",
				trust: "internal",
			});
		}
		return sendJson(res, 404, { error: "not found" });
	});
	return withDeadlines(server);
}
