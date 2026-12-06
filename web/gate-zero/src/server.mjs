import http from "node:http";
import { DISPATCH_HTML, LANDING_HTML, SERVICE_WORKER_JS } from "./pages.mjs";

export const SLUG = "gate_zero";
const PROOF = "offline-cache-remembers-T0-00";
const MAX_BODY_BYTES = 64 * 1024;

const PRIOR_FLIGHT = {
	flight: "AL2602",
	gate: "T0-08",
	status: "retired",
	superseded_by: "/archive/flight.json",
	proof: "offline-cache-remembers-T0-08",
};
const CURRENT_FLIGHT = {
	flight: "AL2602",
	gate: "T0-00",
	status: "last-synced",
	proof: PROOF,
};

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

function sendJson(res, status, value, headers) {
	send(
		res,
		status,
		flatJson(value),
		"application/json; charset=utf-8",
		headers,
	);
}

function sendText(res, status, text, headers) {
	send(res, status, text, "text/plain; charset=utf-8", headers);
}

// Resolves null once the body exceeds the limit; the rest is drained and dropped.
function readBody(req, limit) {
	return new Promise((resolve, reject) => {
		const chunks = [];
		let size = 0;
		req.on("data", (chunk) => {
			size += chunk.length;
			if (size > limit) {
				chunks.length = 0;
				resolve(null);
			} else {
				chunks.push(chunk);
			}
		});
		req.on("end", () => resolve(Buffer.concat(chunks)));
		req.on("error", reject);
	});
}

/** Parse a JSON object or a form-encoded body, as the original service did. */
function parseInput(body, contentType) {
	if (body.length === 0) return {};
	const text = new TextDecoder("utf-8", { fatal: true }).decode(body);
	if (contentType.toLowerCase().includes("json")) {
		const value = JSON.parse(text);
		if (value === null || typeof value !== "object" || Array.isArray(value)) {
			throw new Error("JSON body must be an object");
		}
		return value;
	}
	return Object.fromEntries(new URLSearchParams(text));
}

function getRoute(path, res) {
	if (path === "/") {
		send(res, 200, LANDING_HTML, "text/html; charset=utf-8");
	} else if (path === "/sw.js") {
		send(res, 200, SERVICE_WORKER_JS, "application/javascript");
	} else if (path === "/archive/flight-prior.json") {
		sendJson(res, 200, PRIOR_FLIGHT, {
			"Cache-Control": "public,max-age=86400",
		});
	} else if (path === "/archive/flight.json") {
		sendJson(res, 200, CURRENT_FLIGHT, {
			"Cache-Control": "public,max-age=86400",
		});
	} else if (path === "/dispatch") {
		send(res, 200, DISPATCH_HTML, "text/html; charset=utf-8");
	} else if (path === "/health") {
		sendJson(res, 200, { status: "ok", challenge: SLUG });
	} else {
		sendText(res, 404, "not found");
	}
}

async function postDispatch(req, res, flag) {
	const declared = Number(req.headers["content-length"] ?? 0);
	const body =
		declared > MAX_BODY_BYTES ? null : await readBody(req, MAX_BODY_BYTES);
	if (body === null) {
		return sendText(res, 413, "Request body is too large", {
			Connection: "close",
		});
	}
	let data;
	try {
		data = parseInput(body, req.headers["content-type"] ?? "");
	} catch (error) {
		return sendText(res, 400, error.message);
	}
	if (data.proof === PROOF) return sendJson(res, 200, { flag });
	sendJson(res, 403, { error: "dispatch proof rejected" });
}

/**
 * Build the challenge server. Connections cost a few KB each and every
 * request has a hard deadline, so idle or slow clients cannot starve others.
 */
export function createChallengeServer({ flag, log = console.log }) {
	const server = http.createServer(
		{
			maxHeaderSize: 16 * 1024,
			headersTimeout: 5_000,
			requestTimeout: 10_000,
			connectionsCheckingInterval: 1_000,
		},
		async (req, res) => {
			res.on("finish", () =>
				log(
					`[${SLUG}] ${req.socket.remoteAddress} "${req.method} ${req.url} HTTP/${req.httpVersion}" ${res.statusCode}`,
				),
			);
			try {
				const path = new URL(req.url, "http://challenge").pathname;
				if (req.method === "GET" || req.method === "HEAD") {
					getRoute(path, res);
				} else if (req.method === "POST") {
					if (path === "/dispatch") await postDispatch(req, res, flag);
					else sendText(res, 404, "not found");
				} else {
					sendText(res, 405, "method not allowed", {
						Allow: "GET, HEAD, POST",
					});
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
