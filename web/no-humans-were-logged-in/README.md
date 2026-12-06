# No Humans Were Logged In

ContinuityDesk is a multi-tenant support desk. A Harbor analyst can read a cross-tenant audit export, resolve another tenant's ticket by reference, open its support snapshot, and replay the captured incident request as a Merlion admin whose masked handle is rebuilt from a public staff page.

## Challenge Description

Category: Web

The tenant audit says no administrator entered, but support replay counters disagree. Investigate the missing incident token.

The challenge is hosted by the organizers. No participant files are required from `distrib/`.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. Before deployment, publish the instance URL in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public host. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

Sessions are signed cookies keyed by a random secret generated at startup, so no secret is stored in the repository. A restart only signs players out. Set `SESSION_SECRET` to keep sessions valid across restarts.

## Running the Service

Local Compose runs use `http://localhost:22009`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

One stateless instance is shared by all teams. All data is read-only and held in memory, and sessions live in the player's cookie. The service is a dependency-free Node.js `node:http` server (`src/server.mjs`, fixtures in `src/data.mjs`, pages in `src/pages.mjs`). Idle connections cost a few KB each instead of a worker thread, and every request has hard deadlines (headers within 5 s, the whole request within 10 s), so idle or slow-trickling clients cannot starve other players. Request headers are capped at 16 KiB, login bodies at 64 KiB and open connections at 4000 (Compose raises `nofile` to 8192). Compose also applies CPU, memory, PID and log limits.

Run the unit tests with `node --test` from `src/`.

## Hints

- Compare the audit view with its export, then resolve the support reference; the visible summary omits replay context.
- The snapshot's request fragment keeps every replay header except a masked `X-Act-As`. The UI fragment and the public `/company` page are enough to rebuild that handle.

## Author

Anonymous
