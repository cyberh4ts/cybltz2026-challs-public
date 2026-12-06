# Gate Zero

Afterlight Airways' departures kiosk shows an empty board, but its offline service worker still caches archived flight records.

## Challenge Description

Category: Web

A passenger was assigned to Terminal Zero, a place the live kiosk denies exists. Find what the kiosk remembers when the network disappears.

The challenge is hosted by the organizers. No participant files are required from `distrib/`.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. Before deployment, publish the instance URL in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public host. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

## Running the Service

Local Compose runs use `http://localhost:22006`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

One stateless instance is shared by all teams. The service is a dependency-free Node.js `node:http` server (`src/server.mjs`). Idle connections cost a few KB each instead of a worker thread, and every request has hard deadlines (headers within 5 s, the whole request within 10 s), so idle or slow-trickling clients cannot starve other players. Request headers are capped at 16 KiB, bodies at 64 KiB, and open connections at 4000 (Compose raises `nofile` to 8192). Compose also applies CPU, memory, PID and log limits.

Run the unit tests with `node --test` from `src/`.

## Hints

- View the departures page source: it tries to register a script for offline use. Open that script directly.
- In the worker's install list, compare cached flight records; use the current archive's proof in Dispatch Control's JSON request.

## Author

Anonymous
