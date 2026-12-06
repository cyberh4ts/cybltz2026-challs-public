// Serves the VitePress build out of a private Backblaze B2 bucket.
// Locally the B2 credentials come from .dev.vars; in production they are Worker secrets.

const AUTHORIZE_URL =
	"https://api.backblazeb2.com/b2api/v4/b2_authorize_account";
// Path segments may not start with a dot, so a request can never climb out of the site bucket.
const SAFE_PATH = /^\/(?:[\w-][\w.-]*\/)*(?:[\w-][\w.-]*)?$/;

let session = null;

async function authorize(env) {
	const basic = btoa(`${env.B2_KEY_ID}:${env.B2_APP_KEY}`);
	const res = await fetch(AUTHORIZE_URL, {
		headers: { Authorization: `Basic ${basic}` },
	});
	if (!res.ok) throw new Error(`b2_authorize_account failed: ${res.status}`);
	const body = await res.json();
	return {
		token: body.authorizationToken,
		downloadUrl: body.apiInfo.storageApi.downloadUrl,
	};
}

// cleanUrls: /quickstart is quickstart.html, / is index.html.
function objectName(pathname) {
	if (pathname.endsWith("/")) return `${pathname.slice(1)}index.html`;
	const last = pathname.split("/").pop();
	return last.includes(".") ? pathname.slice(1) : `${pathname.slice(1)}.html`;
}

async function fetchObject(env, name, retry = true) {
	// Cache the resolved session, not the pending promise: Workers can't await a promise
	// that another request started.
	session ??= await authorize(env);
	const current = session;
	const { token, downloadUrl } = current;
	const res = await fetch(`${downloadUrl}/file/${env.B2_BUCKET}/${name}`, {
		headers: { Authorization: token },
	});
	if (res.status === 401 && retry) {
		// B2 auth tokens expire after 24 hours.
		await res.body?.cancel();
		if (session === current) session = null;
		return fetchObject(env, name, false);
	}
	return res;
}

function unavailable() {
	return new Response("Docs are temporarily unavailable.", { status: 503 });
}

async function handle(request, env) {
	if (request.method !== "GET" && request.method !== "HEAD") {
		return new Response("Method not allowed", { status: 405 });
	}
	const { pathname } = new URL(request.url);
	let res = SAFE_PATH.test(pathname)
		? await fetchObject(env, objectName(pathname))
		: null;
	const status = res?.ok ? 200 : 404;
	if (status === 404) {
		await res?.body?.cancel();
		res = await fetchObject(env, "404.html");
		if (!res.ok) {
			await res.body?.cancel();
			return unavailable();
		}
	}
	if (request.method === "HEAD") await res.body?.cancel();
	return new Response(request.method === "HEAD" ? null : res.body, {
		status,
		headers: {
			"content-type":
				res.headers.get("content-type") ?? "application/octet-stream",
			// VitePress puts a content hash in every asset name, so those never change.
			"cache-control":
				status === 200 && pathname.startsWith("/assets/")
					? "public, max-age=31536000, immutable"
					: "public, max-age=300",
		},
	});
}

export default {
	async fetch(request, env) {
		try {
			return await handle(request, env);
		} catch (err) {
			console.error(err);
			return unavailable();
		}
	},
};
