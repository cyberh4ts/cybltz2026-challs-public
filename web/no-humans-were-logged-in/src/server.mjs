import { createHmac, timingSafeEqual } from "node:crypto";
import http from "node:http";
import {
	AUDIT_EVENTS,
	INCIDENT,
	SCHEMA_VERSION,
	SNAPSHOTS,
	TENANTS,
	TICKETS,
	USERS,
} from "./data.mjs";
import { COMPANY_HTML, dashboardHtml, INDEX_HTML } from "./pages.mjs";

export const SLUG = "no_humans_were_logged_in";
const MAX_BODY = 64 * 1024;

const NOT_FOUND_HTML =
	"<!doctype html>\n<html lang=en>\n<title>404 Not Found</title>\n<h1>Not Found</h1>\n<p>The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.</p>\n";
const NOT_ALLOWED_HTML =
	"<!doctype html>\n<html lang=en>\n<title>405 Method Not Allowed</title>\n<h1>Method Not Allowed</h1>\n<p>The method is not allowed for the requested URL.</p>\n";

/** Sort keys recursively, like Python's json.dumps(sort_keys=True). */
function sortKeys(value) {
	if (Array.isArray(value)) return value.map(sortKeys);
	if (value && typeof value === "object") {
		return Object.fromEntries(
			Object.keys(value)
				.sort()
				.map((key) => [key, sortKeys(value[key])]),
		);
	}
	return value;
}

/** Serialize like Flask's jsonify: sorted keys, compact, ASCII-only, trailing newline. */
export function pyJson(value) {
	const text = JSON.stringify(sortKeys(value)).replace(
		/[\u007f-￿]/g,
		(char) => `\\u${char.charCodeAt(0).toString(16).padStart(4, "0")}`,
	);
	return `${text}\n`;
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

const sendJson = (res, status, value, headers) =>
	send(res, status, pyJson(value), "application/json", headers);
const sendHtml = (res, status, html, headers) =>
	send(res, status, html, "text/html; charset=utf-8", headers);

function redirect(res, location, headers = {}) {
	const body = `<!doctype html>\n<html lang=en>\n<title>Redirecting...</title>\n<h1>Redirecting...</h1>\n<p>You should be redirected automatically to the target URL: <a href="${location}">${location}</a>. If not, click the link.\n`;
	sendHtml(res, 302, body, { Location: location, ...headers });
}

const escapeHtml = (text) =>
	text.replace(
		/[&<>"']/g,
		(char) =>
			({
				"&": "&amp;",
				"<": "&lt;",
				">": "&gt;",
				'"': "&#34;",
				"'": "&#39;",
			})[char],
	);

/** Constant-time string comparison that never throws. */
function same(given, expected) {
	const a = Buffer.from(given);
	const b = Buffer.from(expected);
	return a.length === b.length && timingSafeEqual(a, b);
}

/** Session cookies are signed client-side, so the server keeps no per-player state. */
function sessionCookie(secret, userId) {
	const body = Buffer.from(JSON.stringify({ user_id: userId })).toString(
		"base64url",
	);
	const signature = createHmac("sha256", secret)
		.update(body)
		.digest("base64url");
	return `session=${body}.${signature}; HttpOnly; Path=/; SameSite=Lax`;
}

const CLEAR_SESSION =
	"session=; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; HttpOnly; Path=/; SameSite=Lax";

function currentUser(req, secret) {
	const match = /(?:^|;\s*)session=([^;]*)/.exec(req.headers.cookie ?? "");
	if (!match) return null;
	const [body, signature = ""] = match[1].split(".");
	const expected = createHmac("sha256", secret)
		.update(body)
		.digest("base64url");
	if (!same(signature, expected)) return null;
	try {
		const { user_id } = JSON.parse(Buffer.from(body, "base64url").toString());
		return USERS.find((user) => user.id === user_id) ?? null;
	} catch {
		return null;
	}
}

function readForm(req) {
	return new Promise((resolve, reject) => {
		if (Number(req.headers["content-length"] ?? 0) > MAX_BODY) {
			reject(new RangeError("body too large"));
			return;
		}
		const chunks = [];
		let size = 0;
		req.on("data", (chunk) => {
			size += chunk.length;
			if (size > MAX_BODY) {
				reject(new RangeError("body too large"));
				req.destroy();
			} else chunks.push(chunk);
		});
		req.on("end", () => {
			const type = req.headers["content-type"] ?? "";
			const isForm = type
				.toLowerCase()
				.startsWith("application/x-www-form-urlencoded");
			resolve(
				new URLSearchParams(isForm ? Buffer.concat(chunks).toString() : ""),
			);
		});
		req.on("error", reject);
	});
}

function ticketResponse(ticket, includeSupport) {
	const data = {
		id: ticket.id,
		ref: ticket.ref,
		title: ticket.title,
		severity: ticket.severity,
		status: ticket.status,
		body: ticket.body,
		support: null,
	};
	if (includeSupport && ticket.snapshot_id && ticket.snapshot_kid) {
		data.support = {
			snapshot_id: ticket.snapshot_id,
			kid: ticket.snapshot_kid,
			manifest: `/api/snapshots/${ticket.snapshot_id}/manifest?kid=${ticket.snapshot_kid}`,
			capture_policy:
				"support snapshots preserve browser route context, not only screenshots",
		};
	}
	return data;
}

function recentAudit(user, params) {
	const view = params.get("view") ?? "tenant";
	if (view !== "tenant" && view !== "export") {
		return [
			400,
			{ error: "unknown audit view", available_views: ["tenant", "export"] },
		];
	}
	const slug = TENANTS.get(user.tenant_id);
	const newestFirst = AUDIT_EVENTS.toReversed();
	const rows =
		view === "tenant"
			? newestFirst.filter((row) => row.tenant_slug === slug)
			: newestFirst;
	const omitted =
		view === "tenant"
			? AUDIT_EVENTS.filter((row) => row.tenant_slug !== slug).length
			: 0;
	return [
		200,
		{
			view,
			rows: rows.slice(0, 8),
			meta: {
				available_views: ["tenant", "export"],
				export_url: "/api/audit/recent?view=export",
				tenant_view_omitted_foreign_rows: omitted,
				redaction_model: "foreign export rows preserve correlation fields only",
			},
		},
	];
}

function snapshotFor(id, params) {
	const snapshot = SNAPSHOTS.get(id);
	if (!snapshot) return [404, { error: "snapshot not found" }];
	if (!same(params.get("kid") ?? "", snapshot.kid)) {
		return [403, { error: "snapshot key id required" }];
	}
	return [200, snapshot];
}

function incidentByCode(code, headers, flag) {
	if (code !== INCIDENT.public_code)
		return [404, { error: "incident not found" }];
	const replay = {
		tenant: headers["x-tenant-slug"] ?? "",
		token: headers["x-support-replay"] ?? "",
		trace: headers["x-replay-trace"] ?? "",
		actAs: headers["x-act-as"] ?? "",
	};
	if (!Object.values(replay).every(Boolean)) {
		return [403, { error: "replay context incomplete" }];
	}
	// The flaw: a replayed service context may act as the human owner the caller names.
	const mismatched = [
		["X-Tenant-Slug", same(replay.tenant, TENANTS.get(INCIDENT.tenant_id))],
		["X-Support-Replay", same(replay.token, INCIDENT.replay_token)],
		["X-Replay-Trace", same(replay.trace, INCIDENT.replay_trace)],
		["X-Act-As", same(replay.actAs, INCIDENT.owner_username)],
	]
		.filter(([, ok]) => !ok)
		.map(([name]) => name);
	if (mismatched.length) {
		return [
			403,
			{
				error: "replay context does not match this incident",
				mismatched_headers: mismatched,
			},
		];
	}
	return [
		200,
		{
			id: INCIDENT.id,
			public_code: INCIDENT.public_code,
			title: INCIDENT.title,
			actor: replay.actAs,
			tenant: replay.tenant,
			human_admin_login: false,
			incident_token: flag,
		},
	];
}

/** Routes behind the analyst login; each returns [status, body]. */
const API_ROUTES = [
	[/^\/api\/me$/, (user) => [200, pick(user, USER_FIELDS)]],
	[
		/^\/api\/tickets$/,
		(user) => [
			200,
			{
				tickets: TICKETS.filter(
					(ticket) => ticket.tenant_id === user.tenant_id,
				).map((ticket) => ticketResponse(ticket, false)),
				templates: { by_ref: "/api/tickets/ref/{ref}" },
				note: "List view is tenant-scoped. Reference lookup is used by the support export drawer.",
			},
		],
	],
	[
		// The flaw: reference lookup forgets the tenant check the list view has.
		/^\/api\/tickets\/ref\/([^/].*)$/,
		(_user, [ref]) => {
			const ticket = TICKETS.find((item) => item.ref === ref);
			return ticket
				? [200, ticketResponse(ticket, true)]
				: [404, { error: "ticket reference not found" }];
		},
	],
	[
		/^\/api\/tickets\/(\d+)$/,
		(user, [id]) => {
			const ticket = TICKETS.find(
				(item) => item.id === Number(id) && item.tenant_id === user.tenant_id,
			);
			return ticket
				? [200, ticketResponse(ticket, false)]
				: [404, { error: "ticket not found" }];
		},
	],
	[
		/^\/api\/audit\/recent$/,
		(user, _match, ctx) => recentAudit(user, ctx.params),
	],
	[
		/^\/api\/snapshots\/([^/]+)\/manifest$/,
		(_user, [id], ctx) => {
			const [status, found] = snapshotFor(id, ctx.params);
			return status === 200 ? [200, found.manifest] : [status, found];
		},
	],
	[
		/^\/api\/snapshots\/([^/]+)\/fragments\/([^/]+)$/,
		(_user, [id, name], ctx) => {
			const [status, found] = snapshotFor(id, ctx.params);
			if (status !== 200) return [status, found];
			if (!Object.hasOwn(found.fragments, name)) {
				return [
					404,
					{
						error: "fragment not found",
						available: Object.keys(found.fragments).sort(),
					},
				];
			}
			return [200, found.fragments[name]];
		},
	],
	[
		/^\/api\/incidents\/by-code\/([^/]+)$/,
		(_user, [code], ctx) => incidentByCode(code, ctx.headers, ctx.flag),
	],
	[
		/^\/api\/incidents\/\d+$/,
		() => [
			404,
			{ error: "incident IDs are internal; use captured public incident code" },
		],
	],
];

const USER_FIELDS = [
	"id",
	"tenant_id",
	"email",
	"username",
	"display_name",
	"role",
	"department",
];
const pick = (object, keys) =>
	Object.fromEntries(keys.map((key) => [key, object[key]]));

const VARY = { Vary: "Cookie" };

async function login(req, res, secret) {
	let form;
	try {
		form = await readForm(req);
	} catch {
		return send(
			res,
			413,
			"request body too large\n",
			"text/plain; charset=utf-8",
		);
	}
	const email = form.get("email") ?? "";
	const password = form.get("password") ?? "";
	const user = USERS.find(
		(item) =>
			item.email === email &&
			item.password !== null &&
			same(password, item.password),
	);
	if (!user || user.role === "service" || user.role === "admin") {
		return send(res, 403, "invalid credentials\n", "text/plain; charset=utf-8");
	}
	redirect(res, "/dashboard", {
		...VARY,
		"Set-Cookie": sessionCookie(secret, user.id),
	});
}

function getRoute(req, res, path, params, { flag, secret }) {
	if (path === "/health") {
		return sendJson(res, 200, { ok: true, schema: SCHEMA_VERSION });
	}
	if (path === "/company") return sendHtml(res, 200, COMPANY_HTML);
	const user = currentUser(req, secret);
	if (path === "/") {
		return user
			? redirect(res, "/dashboard", VARY)
			: sendHtml(res, 200, INDEX_HTML, VARY);
	}
	if (path === "/dashboard") {
		return user
			? sendHtml(res, 200, dashboardHtml(escapeHtml(user.email)), VARY)
			: redirect(res, "/", VARY);
	}
	if (path === "/logout") {
		return redirect(res, "/", { ...VARY, "Set-Cookie": CLEAR_SESSION });
	}
	for (const [pattern, handler] of API_ROUTES) {
		const match = pattern.exec(path);
		if (!match) continue;
		if (!user) return sendJson(res, 401, { error: "login required" }, VARY);
		const ctx = { params, headers: req.headers, flag };
		const [status, body] = handler(user, match.slice(1), ctx);
		return sendJson(res, status, body, VARY);
	}
	sendHtml(res, 404, NOT_FOUND_HTML);
}

const GET_PATHS = [
	/^\/(?:health|company|dashboard|logout)?$/,
	...API_ROUTES.map(([pattern]) => pattern),
];

function allowedMethods(path) {
	if (path === "/login") return "OPTIONS, POST";
	return GET_PATHS.some((pattern) => pattern.test(path))
		? "GET, HEAD, OPTIONS"
		: null;
}

/** Decode the path once before routing, like Werkzeug; bad escapes stay literal. */
function decodePath(raw) {
	try {
		return decodeURIComponent(raw);
	} catch {
		return raw;
	}
}

/**
 * Build the challenge server. Connections cost a few KB each and every
 * request has a hard deadline, so idle or slow clients cannot starve others.
 */
export function createChallengeServer({ flag, secret, log = console.log }) {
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
				const target = req.url.split("#", 1)[0];
				const queryAt = target.indexOf("?");
				const path = decodePath(
					queryAt < 0 ? target : target.slice(0, queryAt),
				);
				const params = new URLSearchParams(
					queryAt < 0 ? "" : target.slice(queryAt + 1),
				);
				const allowed = allowedMethods(path);
				if (!allowed) return sendHtml(res, 404, NOT_FOUND_HTML);
				if (req.method === "OPTIONS") {
					return sendHtml(res, 200, "", { Allow: allowed });
				}
				if (path === "/login" && req.method === "POST") {
					return await login(req, res, secret);
				}
				if (
					path !== "/login" &&
					(req.method === "GET" || req.method === "HEAD")
				) {
					return getRoute(req, res, path, params, { flag, secret });
				}
				sendHtml(res, 405, NOT_ALLOWED_HTML, { Allow: allowed });
			} catch {
				if (!res.headersSent) {
					send(res, 500, "internal error\n", "text/plain; charset=utf-8");
				} else res.destroy();
			}
		},
	);
	server.keepAliveTimeout = 5_000;
	server.maxHeadersCount = 64;
	server.maxRequestsPerSocket = 100;
	server.maxConnections = 4_000;
	return server;
}
