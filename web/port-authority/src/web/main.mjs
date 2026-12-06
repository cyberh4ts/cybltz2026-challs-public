import { createWebServer, SLUG } from "./server.mjs";

if (!process.env.MANIFEST_SIGNING_KEY) {
	console.error("MANIFEST_SIGNING_KEY is not set");
	process.exit(1);
}
const port = Number(process.env.PORT ?? 8080);

const server = createWebServer();
server.listen(port, "0.0.0.0", () =>
	console.log(`${SLUG} listening on ${port}`),
);

for (const signal of ["SIGINT", "SIGTERM"]) {
	process.on(signal, () => {
		server.close(() => process.exit(0));
		server.closeAllConnections();
	});
}
