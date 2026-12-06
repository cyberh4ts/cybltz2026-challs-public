import { serve } from "@hono/node-server";
import { createApp } from "./app.mjs";

const app = createApp({
	flag: process.env.FLAG ?? "CYBLTZ2026{fake_flag_for_testing}",
});
const port = Number(process.env.PORT ?? 8080);

serve({ fetch: app.fetch, port }, () => console.log(`listening on :${port}`));
