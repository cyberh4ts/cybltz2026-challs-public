import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import fs from "node:fs";
import fsp from "node:fs/promises";
import http from "node:http";
import path from "node:path";

export const SLUG = "port_authority";

const MAX_PREVIEW_BYTES = 12000;
const MAX_MANIFEST_BYTES = 4096;
const MAX_BODY_BYTES = 65536;
const MAX_STAGED_MANIFESTS = 4096;
const MANIFEST_RETENTION_SECONDS = 6 * 60 * 60;
const MANIFEST_ID_RE = /^[0-9a-f]{16}$/;
const PREVIEW_DEADLINE_MS = 3000;

const INDEX_HTML = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Port Authority Label Desk</title>
  <style>
    :root { color-scheme: light dark; }
    body { margin: 0; font-family: Arial, sans-serif; background: #f4f7f8; color: #142024; }
    main { max-width: 960px; margin: 0 auto; padding: 36px 18px; }
    header { border-bottom: 3px solid #1d6f78; padding-bottom: 18px; margin-bottom: 28px; }
    h1 { margin: 0 0 8px; font-size: 34px; }
    h2 { margin-top: 0; }
    .panel { background: #fff; border: 1px solid #d5e1e3; border-radius: 6px; padding: 18px; margin: 18px 0; }
    label { display: block; font-weight: 700; margin-bottom: 8px; }
    input, textarea { width: 100%; box-sizing: border-box; padding: 10px; border: 1px solid #aebfc3; border-radius: 4px; font-size: 15px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    textarea { min-height: 150px; }
    button { margin-top: 12px; padding: 10px 14px; border: 0; border-radius: 4px; color: white; background: #1d6f78; font-weight: 700; cursor: pointer; }
    code { background: #eaf1f2; padding: 2px 4px; border-radius: 3px; }
    .muted { color: #527074; }
    @media (prefers-color-scheme: dark) {
      body { background: #101719; color: #edf4f5; }
      .panel { background: #172124; border-color: #2d4449; }
      input, textarea { background: #101719; color: #edf4f5; border-color: #476166; }
      code { background: #26383c; }
      .muted { color: #a8c3c8; }
    }
  </style>
</head>
<body>
<main>
  <header>
    <h1>Port Authority Label Desk</h1>
    <p>Preview cargo label resources and stage manifest drafts before internal queue import.</p>
  </header>

  <section class="panel">
    <h2>Remote Label Preview</h2>
    <form action="/preview" method="get">
      <label for="url">Resource URL</label>
      <input id="url" name="url" value="http://example.com/" autocomplete="off">
      <button type="submit">Preview</button>
    </form>
  </section>

  <section class="panel">
    <h2>Stage Manifest Draft</h2>
    <p class="muted">Bring the release record returned by Berth Control. Drafts are stored as public resources for later operator import by reference.</p>
    <form action="/manifest/preview" method="post">
      <label for="release_record">Berth release record</label>
      <input id="release_record" name="release_record" autocomplete="off" required>
      <label for="manifest">Manifest JSON</label>
      <textarea id="manifest" name="manifest" spellcheck="false">{
  "cargo": "SIT-TRAINING-CONTAINER",
  "destination": "BRANI_GATE_04",
  "profile": "standard.label"
}</textarea>
      <button type="submit">Stage Manifest</button>
    </form>
  </section>

  <section class="panel">
    <h2>Operator Notes</h2>
    <p>Internal automation is currently being migrated to the new cargo job API.</p>
    <p>Public portal health: <code>/health</code></p>
  </section>
</main>
</body>
</html>
`;

/** Encode a string like Python's json.dumps default (ensure_ascii=True). */
function pyStr(value) {
	let out = '"';
	for (const ch of value) {
		const code = ch.codePointAt(0);
		if (ch === '"') out += '\\"';
		else if (ch === "\\") out += "\\\\";
		else if (ch === "\n") out += "\\n";
		else if (ch === "\r") out += "\\r";
		else if (ch === "\t") out += "\\t";
		else if (ch === "\b") out += "\\b";
		else if (ch === "\f") out += "\\f";
		else if (code < 0x20) out += `\\u${code.toString(16).padStart(4, "0")}`;
		else if (code < 0x80) out += ch;
		else if (code > 0xffff) {
			const c = code - 0x10000;
			const hi = 0xd800 + (c >> 10);
			const lo = 0xdc00 + (c & 0x3ff);
			out += `\\u${hi.toString(16).padStart(4, "0")}\\u${lo.toString(16).padStart(4, "0")}`;
		} else out += `\\u${code.toString(16).padStart(4, "0")}`;
	}
	return `${out}"`;
}

/** json.dumps({cargo,destination,profile,nonce}, sort_keys=True, separators=(",",":")). */
function canonicalPayload(cargo, destination, profile, nonce) {
	return Buffer.from(
		`{"cargo":${pyStr(cargo)},"destination":${pyStr(destination)},"nonce":${pyStr(nonce)},"profile":${pyStr(profile)}}`,
	);
}

export function stageTokenFor(
	signingKey,
	{ cargo, destination, profile, nonce },
) {
	return createHmac("sha256", signingKey)
		.update(canonicalPayload(cargo, destination, profile, nonce))
		.digest("hex");
}

function stagingToken(signingKey, manifest) {
	return stageTokenFor(signingKey, {
		cargo: manifest.cargo,
		destination: manifest.destination,
		profile: manifest.profile,
		nonce: manifest._stage_nonce,
	});
}

export { legacyProfileAlias };

/**
 * The staging desk stores profile names in the legacy alias form consumed by
 * the internal importer. Percent signs are preserved so already-aliased
 * profiles are not double-encoded.
 */
function legacyProfileAlias(value) {
	let out = "";
	for (const ch of String(value).trim()) {
		if (ch === ".") out += "%2e";
		else if (ch === "/") out += "%2f";
		else if (ch === "\\") out += "%5c";
		else out += ch;
	}
	return out;
}

function compactManifest(data) {
	const manifest = {};
	for (const key of ["cargo", "destination", "profile"]) {
		if (Object.hasOwn(data, key)) manifest[key] = data[key];
	}
	if ("profile" in manifest)
		manifest.profile = legacyProfileAlias(manifest.profile);
	return manifest;
}

function constantTimeEquals(value, expected) {
	if (typeof value !== "string") return false;
	const a = Buffer.from(value, "utf8");
	const b = Buffer.from(expected, "utf8");
	return a.length === b.length && timingSafeEqual(a, b);
}

function sortedJson(obj) {
	const sorted = {};
	for (const key of Object.keys(obj).sort()) sorted[key] = obj[key];
	return `${JSON.stringify(sorted, null, 2)}\n`;
}

function send(res, status, body, type, headers = {}) {
	const payload = Buffer.isBuffer(body) ? body : Buffer.from(body);
	res.writeHead(status, {
		"Content-Type": type,
		"Content-Length": payload.length,
		...headers,
	});
	res.end(payload);
}

function sendJson(res, status, value, headers) {
	send(res, status, JSON.stringify(value), "application/json", headers);
}

/** Bounded, redirect-free upstream fetch mirroring upstream_runtime.fetch_bounded. */
async function fetchBounded(url, limit, deadlineMs = PREVIEW_DEADLINE_MS) {
	const controller = new AbortController();
	const timer = setTimeout(() => controller.abort(), deadlineMs);
	try {
		const response = await fetch(url, {
			redirect: "manual",
			signal: controller.signal,
			headers: { "Accept-Encoding": "identity" },
		});
		const encoding = (
			response.headers.get("content-encoding") ?? "identity"
		).toLowerCase();
		if (encoding !== "" && encoding !== "identity") {
			throw new Error("compressed preview resources are not supported");
		}
		const reader = response.body?.getReader();
		const chunks = [];
		let total = 0;
		if (reader) {
			while (total < limit) {
				const { done, value } = await reader.read();
				if (done) break;
				chunks.push(value);
				total += value.length;
			}
			await reader.cancel().catch(() => {});
		}
		const body = Buffer.concat(chunks.map((c) => Buffer.from(c))).subarray(
			0,
			limit,
		);
		return { status: response.status, headers: response.headers, body };
	} finally {
		clearTimeout(timer);
	}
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

async function pruneStaged(uploadRoot) {
	let count = 0;
	const now = Date.now();
	let entries;
	try {
		entries = await fsp.readdir(uploadRoot);
	} catch {
		return 0;
	}
	for (const name of entries) {
		if (!name.endsWith(".json")) continue;
		const full = path.join(uploadRoot, name);
		try {
			const stat = await fsp.stat(full);
			if (now - stat.mtimeMs >= MANIFEST_RETENTION_SECONDS * 1000) {
				await fsp.rm(full, { force: true });
			} else {
				count += 1;
			}
		} catch {
			/* ignore */
		}
	}
	return count;
}

async function handlePreview(url, res) {
	const target = url.searchParams.get("url") ?? "";
	let scheme;
	try {
		scheme = new URL(target).protocol;
	} catch {
		scheme = "";
	}
	if (scheme !== "http:" && scheme !== "https:") {
		return send(
			res,
			400,
			"previewer only supports http and https resources\n",
			"text/plain; charset=utf-8",
		);
	}
	try {
		const { status, headers, body } = await fetchBounded(
			target,
			MAX_PREVIEW_BYTES,
		);
		return send(
			res,
			status,
			body,
			headers.get("content-type") ?? "text/plain; charset=utf-8",
			{
				"X-Preview-Status": String(status),
			},
		);
	} catch (error) {
		return send(
			res,
			502,
			`preview fetch failed: ${error.message}\n`,
			"text/plain; charset=utf-8",
		);
	}
}

async function handleStage(req, body, res, opts) {
	const contentType = (req.headers["content-type"] ?? "").toLowerCase();
	const isJson = contentType.includes("application/json");
	let raw;
	let formReleaseRecord = null;
	if (isJson) {
		raw = body.toString("utf8");
	} else {
		const form = new URLSearchParams(body.toString("utf8"));
		raw = form.get("manifest") ?? "";
		formReleaseRecord = form.get("release_record");
	}

	if (Buffer.byteLength(raw, "utf8") > MAX_MANIFEST_BYTES) {
		return sendJson(res, 413, { error: "manifest draft is too large" });
	}

	let data;
	try {
		data = JSON.parse(raw);
	} catch (error) {
		return sendJson(res, 400, {
			error: `manifest is not valid JSON: ${error.message}`,
		});
	}
	if (data === null || typeof data !== "object" || Array.isArray(data)) {
		return sendJson(res, 400, { error: "manifest must be a JSON object" });
	}

	const headerRecord = req.headers["x-release-record"];
	const releaseRecord =
		(Array.isArray(headerRecord) ? headerRecord[0] : headerRecord) ||
		(isJson ? data.release_record : formReleaseRecord) ||
		"";
	if (!constantTimeEquals(releaseRecord, opts.releaseRecord)) {
		return sendJson(res, 403, {
			error: "Berth Control release record required",
		});
	}

	const manifest = compactManifest(data);
	const missing = ["cargo", "destination", "profile"].filter(
		(key) => !(key in manifest),
	);
	if (missing.length) {
		return sendJson(res, 400, {
			error: "manifest is missing required fields",
			missing,
		});
	}
	if (
		typeof manifest.cargo !== "string" ||
		typeof manifest.destination !== "string"
	) {
		return sendJson(res, 400, {
			error: "cargo and destination must be strings",
		});
	}

	manifest._staged_by = "manifest-desk";
	manifest._stage_nonce = randomBytes(16).toString("hex");
	manifest._stage_token = stagingToken(opts.signingKey, manifest);

	const manifestId = randomBytes(8).toString("hex");
	const encoded = sortedJson(manifest);
	if (Buffer.byteLength(encoded, "utf8") > MAX_MANIFEST_BYTES) {
		return sendJson(res, 413, { error: "staged manifest is too large" });
	}

	const count = await pruneStaged(opts.uploadRoot);
	if (count >= MAX_STAGED_MANIFESTS) {
		return sendJson(
			res,
			503,
			{ error: "staging desk is at capacity; retry later" },
			{ "Retry-After": "10" },
		);
	}
	const out = path.join(opts.uploadRoot, `${manifestId}.json`);
	try {
		const tmp = `${out}.${randomBytes(8).toString("hex")}.tmp`;
		await fsp.writeFile(tmp, encoded);
		await fsp.rename(tmp, out);
	} catch {
		return sendJson(res, 503, {
			error: "staging storage unavailable; retry later",
		});
	}

	return sendJson(res, 201, {
		manifest_id: manifestId,
		public_path: `/uploads/${manifestId}.json`,
		internal_manifest_url: `${opts.internalSelfUrl}/uploads/${manifestId}.json`,
		created_at: Math.floor(Date.now() / 1000),
	});
}

async function handleGetManifest(manifestId, res, opts) {
	if (!MANIFEST_ID_RE.test(manifestId)) {
		return send(res, 404, "manifest not found\n", "text/plain; charset=utf-8");
	}
	const full = path.join(opts.uploadRoot, `${manifestId}.json`);
	try {
		const stat = await fsp.stat(full);
		if (Date.now() - stat.mtimeMs >= MANIFEST_RETENTION_SECONDS * 1000) {
			await fsp.rm(full, { force: true });
			throw new Error("expired");
		}
		const buf = await fsp.readFile(full);
		return send(res, 200, buf, "application/json");
	} catch {
		return send(res, 404, "manifest not found\n", "text/plain; charset=utf-8");
	}
}

async function handleHealth(res, opts) {
	let apiState = "internal api unavailable";
	try {
		const { body } = await fetchBounded(
			`${opts.internalApiUrl}/health`,
			1024,
			1500,
		);
		apiState = body.toString("utf8").trim();
	} catch {
		/* keep default */
	}
	return sendJson(res, 200, { public: "ok", internal: apiState });
}

export function createWebServer(options = {}) {
	const opts = {
		signingKey: options.signingKey ?? process.env.MANIFEST_SIGNING_KEY,
		releaseRecord:
			options.releaseRecord ??
			process.env.RELEASE_RECORD ??
			"BR42-A13428DC7E9AAD8EFBFAB5D1",
		uploadRoot:
			options.uploadRoot ??
			process.env.UPLOAD_ROOT ??
			"/var/lib/port-authority/uploads",
		internalApiUrl: (
			options.internalApiUrl ??
			process.env.INTERNAL_API_URL ??
			"http://api:9000"
		).replace(/\/$/, ""),
		internalSelfUrl: (
			options.internalSelfUrl ??
			process.env.INTERNAL_SELF_URL ??
			"http://web:8080"
		).replace(/\/$/, ""),
		log: options.log ?? console.log,
	};
	fs.mkdirSync(opts.uploadRoot, { recursive: true });

	const server = http.createServer(
		{
			maxHeaderSize: 16 * 1024,
			headersTimeout: 5_000,
			requestTimeout: 15_000,
			connectionsCheckingInterval: 1_000,
		},
		(req, res) => {
			res.on("finish", () =>
				opts.log(
					`[${SLUG}] ${req.socket.remoteAddress} "${req.method} ${req.url}" ${res.statusCode}`,
				),
			);
			handle(req, res, opts).catch(() => {
				if (!res.headersSent)
					send(res, 500, "internal error\n", "text/plain; charset=utf-8");
				else res.destroy();
			});
		},
	);
	server.keepAliveTimeout = 5_000;
	server.headersTimeout = 5_000;
	server.requestTimeout = 15_000;
	server.maxHeadersCount = 64;
	server.maxRequestsPerSocket = 100;
	server.maxConnections = 4_000;
	return server;
}

async function handle(req, res, opts) {
	const url = new URL(req.url.split("#", 1)[0], "http://localhost");
	const pathname = url.pathname;

	if (req.method === "GET" || req.method === "HEAD") {
		if (pathname === "/")
			return send(res, 200, INDEX_HTML, "text/html; charset=utf-8");
		if (pathname === "/health") return handleHealth(res, opts);
		if (pathname === "/preview") return handlePreview(url, res);
		const m = /^\/uploads\/([^/]+)\.json$/.exec(pathname);
		if (m) return handleGetManifest(m[1], res, opts);
		return send(res, 404, "not found\n", "text/plain; charset=utf-8");
	}
	if (req.method === "POST" && pathname === "/manifest/preview") {
		let body;
		try {
			body = await readBody(req);
		} catch {
			return sendJson(res, 413, { error: "manifest draft is too large" });
		}
		return handleStage(req, body, res, opts);
	}
	return send(res, 405, "method not allowed\n", "text/plain; charset=utf-8", {
		Allow: "GET, HEAD, POST",
	});
}
