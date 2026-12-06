import { randomBytes } from "node:crypto";
import { fileURLToPath } from "node:url";
import { serveStatic } from "@hono/node-server/serve-static";
import { Hono } from "hono";
import { bodyLimit } from "hono/body-limit";
import { HTTPException } from "hono/http-exception";
import { z } from "zod";
import {
	buy,
	EQUIPMENT,
	EQUIPMENT_IDS,
	FLAG_PRICE,
	GameError,
	newGame,
	OFFLINE_CAP_SECONDS,
	pricesFor,
	rateOf,
	settle,
} from "./lib/game.mjs";
import { CorruptSave, seal, unseal } from "./lib/save.mjs";

const SaveRequest = z.object({ save: z.string().max(4096) });
const BuyRequest = SaveRequest.extend({
	item: z.enum([...EQUIPMENT_IDS, "flag"]),
});

const now = () => Math.floor(Date.now() / 1000);

async function readBody(c, schema) {
	try {
		return schema.parse(await c.req.json());
	} catch {
		throw new HTTPException(400, { message: "bad request" });
	}
}

// `state` is the plaintext of `save`. `rate` and `prices` are sent so the page
// doesn't need its own copy of the rules.
function respond(c, state, extra = {}) {
	return c.json({
		save: seal(state),
		state,
		rate: rateOf(state.owned),
		prices: pricesFor(state.owned),
		...extra,
	});
}

const catalogue = Object.fromEntries(
	Object.entries(EQUIPMENT).map(([id, { name, rate }]) => [id, { name, rate }]),
);

export function createApp({ flag }) {
	const app = new Hono();

	app.use(
		"/api/*",
		bodyLimit({
			maxSize: 8 * 1024,
			onError: (c) => c.json({ error: "bad request" }, 413),
		}),
	);

	app.get("/api/shop", (c) =>
		c.json({
			offlineCapSeconds: OFFLINE_CAP_SECONDS,
			flagPrice: FLAG_PRICE,
			equipment: catalogue,
		}),
	);

	app.post("/api/new", (c) =>
		respond(c, newGame(`guest-${randomBytes(3).toString("hex")}`, now())),
	);

	const haul = async (c) => {
		const { save } = await readBody(c, SaveRequest);
		return respond(c, settle(unseal(save), now()));
	};
	app.post("/api/haul", haul);
	// The old name: EasyPrivacy blocks any request ending in /api/collect, so the
	// page doesn't use it, but players' scripts written against it keep working.
	app.post("/api/collect", haul);

	app.post("/api/buy", async (c) => {
		const { save, item } = await readBody(c, BuyRequest);
		const state = buy(settle(unseal(save), now()), item);
		return respond(c, state, item === "flag" ? { flag } : {});
	});

	app.use(
		"/*",
		serveStatic({ root: fileURLToPath(new URL("./public", import.meta.url)) }),
	);

	app.onError((err, c) => {
		if (err instanceof HTTPException)
			return c.json({ error: err.message }, err.status);
		if (err instanceof CorruptSave || err instanceof GameError) {
			return c.json({ error: err.message }, 400);
		}
		console.error(err);
		return c.json({ error: "internal error" }, 500);
	});

	return app;
}
