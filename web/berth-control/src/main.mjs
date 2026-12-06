import { createChallengeServer, SLUG } from "./server.mjs";

const flag = process.env.FLAG;
if (!flag) {
	console.error("FLAG is not set");
	process.exit(1);
}
const releaseRecord =
	process.env.RELEASE_RECORD || "BR42-A13428DC7E9AAD8EFBFAB5D1";
const port = Number(process.env.PORT ?? 8080);

const server = createChallengeServer({ flag, releaseRecord });
server.listen(port, "0.0.0.0", () =>
	console.log(`${SLUG} listening on ${port}`),
);

for (const signal of ["SIGINT", "SIGTERM"]) {
	process.on(signal, () => {
		server.close(() => process.exit(0));
		server.closeAllConnections();
	});
}
