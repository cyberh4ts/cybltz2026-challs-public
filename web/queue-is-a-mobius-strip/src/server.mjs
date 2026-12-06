import { createHmac, timingSafeEqual } from "node:crypto";
import http from "node:http";

export const SLUG = "queue_is_a_mobius_strip";

const LANDING_HTML =
	"<h1>Waterfront Queue</h1><p>Use /issue?name=guest&amp;lane=visitor and present the ticket at /gate?ticket=...</p><p>Kiosk labels are signed as received. The gate normalizes the saved label before routing.</p><p><a href='/lanes'>Lane status board</a></p>";
const LANES = {
	visitor: "open",
	"visitor/express": "retired",
	"visitor/priority": "open",
};
const ADMITTED_LANES = new Set(["visitor", "visitor/priority"]);
const PRIORITY_LANE = "visitor/priority";

/** Serialize a flat object like Python's json.dumps, which the writeup quotes. */
export function flatJson(value) {
	const fields = Object.entries(value).map(
		([key, item]) => `${JSON.stringify(key)}: ${JSON.stringify(item)}`,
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

function sendJson(res, status, value) {
	send(res, status, flatJson(value), "application/json; charset=utf-8");
}

function sendText(res, status, text, headers) {
	send(res, status, text, "text/plain; charset=utf-8", headers);
}

/** Last non-empty value of a query parameter, like Python's parse_qs(...)[-1]. */
function queryValue(params, name, fallback) {
	const values = params.getAll(name).filter((value) => value !== "");
	return values.length ? values[values.length - 1] : fallback;
}

/** Percent-decode once like Python's urllib.parse.unquote; bad escapes stay literal. */
export function unquote(text) {
	return text.replace(/(?:%[0-9A-Fa-f]{2})+/g, (run) =>
		Buffer.from(run.replaceAll("%", ""), "hex").toString("utf8"),
	);
}

function sign(key, body) {
	return createHmac("sha256", key).update(body).digest();
}

export function issueTicket(key, payload) {
	const body = Buffer.from(JSON.stringify(payload));
	return `${body.toString("base64url")}.${sign(key, body).toString("base64url")}`;
}

/** Verify the HMAC over the exact signed bytes, then parse them. */
export function readTicket(key, ticket) {
	const dot = ticket.indexOf(".");
	if (dot < 0) throw new Error("malformed ticket");
	const body = Buffer.from(ticket.slice(0, dot), "base64url");
	const signature = Buffer.from(ticket.slice(dot + 1), "base64url");
	const expected = sign(key, body);
	if (
		signature.length !== expected.length ||
		!timingSafeEqual(signature, expected)
	) {
		throw new Error("bad signature");
	}
	return JSON.parse(body.toString("utf8"));
}

function issue(params, res, key) {
	const name = Array.from(queryValue(params, "name", "guest"))
		.slice(0, 32)
		.join("");
	const lane = queryValue(params, "lane", "visitor");
	if (
		!lane.startsWith("visitor") ||
		lane.includes("/") ||
		Array.from(lane).length > 64
	) {
		return sendJson(res, 400, {
			error: "only visitor lanes without path separators are issued publicly",
		});
	}
	const ticket = issueTicket(key, { name, lane });
	sendJson(res, 200, { ticket, kiosk_lane: lane });
}

function gate(params, res, key, flag) {
	let payload;
	try {
		payload = readTicket(key, queryValue(params, "ticket", ""));
	} catch {
		return sendJson(res, 400, { error: "invalid ticket" });
	}
	// The vulnerability: the signed label is decoded again after verification.
	const gateLane = unquote(String(payload.lane ?? ""));
	const result = {
		name: payload.name ?? null,
		gate_lane: gateLane,
		admitted: ADMITTED_LANES.has(gateLane),
	};
	if (gateLane === PRIORITY_LANE) result.flag = flag;
	sendJson(res, 200, result);
}

function getRoute(path, params, res, { flag, signingKey }) {
	if (path === "/") {
		send(res, 200, LANDING_HTML, "text/html; charset=utf-8");
	} else if (path === "/lanes") {
		sendJson(res, 200, LANES);
	} else if (path === "/issue") {
		issue(params, res, signingKey);
	} else if (path === "/gate") {
		gate(params, res, signingKey, flag);
	} else if (path === "/health") {
		sendJson(res, 200, { status: "ok", challenge: SLUG });
	} else {
		sendText(res, 404, "not found");
	}
}

/**
 * Build the challenge server. Connections cost a few KB each and every
 * request has a hard deadline, so idle or slow clients cannot starve others.
 */
export function createChallengeServer({ flag, signingKey, log = console.log }) {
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
			try {
				const target = req.url.split("#", 1)[0];
				const queryAt = target.indexOf("?");
				const path = queryAt < 0 ? target : target.slice(0, queryAt);
				const params = new URLSearchParams(
					queryAt < 0 ? "" : target.slice(queryAt + 1),
				);
				if (req.method === "GET" || req.method === "HEAD") {
					getRoute(path, params, res, { flag, signingKey });
				} else {
					sendText(res, 405, "use GET", { Allow: "GET, HEAD" });
				}
			} catch {
				if (!res.headersSent) sendText(res, 500, "internal error");
				else res.destroy();
			}
		},
	);
	server.keepAliveTimeout = 5_000;
	server.maxHeadersCount = 64;
	server.maxRequestsPerSocket = 100;
	server.maxConnections = 4_000;
	return server;
}
