import { randomBytes } from "node:crypto";
import { createChallengeServer, SLUG } from "./server.mjs";

const flag = process.env.FLAG;
if (!flag) {
	console.error("FLAG is not set");
	process.exit(1);
}
// A fresh random key per start is fine: a restart only invalidates issued tickets.
const signingKey = process.env.SIGNING_KEY || randomBytes(32);
const port = Number(process.env.PORT ?? 8080);

const server = createChallengeServer({ flag, signingKey });
server.listen(port, "0.0.0.0", () =>
	console.log(`${SLUG} listening on ${port}`),
);

for (const signal of ["SIGINT", "SIGTERM"]) {
	process.on(signal, () => {
		server.close(() => process.exit(0));
		server.closeAllConnections();
	});
}
