# The Queue Is a Mobius Strip

The Waterfront Queue kiosk signs visitor tickets, and the gate decodes the signed lane label once more before routing, so a double-encoded slash reaches the priority lane with a valid signature.

## Challenge Description

Category: Web

A signed visitor ticket reached the priority lane without a bad signature. Find where the kiosk and gate disagree.

The challenge is hosted by the organizers. No participant files are required from `distrib/`.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. Before deployment, publish the instance URL in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public host. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

Tickets are signed with a random key generated at startup, so no secret is stored in the repository. A restart invalidates tickets already issued, which only means players request a new one. Set `SIGNING_KEY` to keep tickets valid across restarts.

## Running the Service

Local Compose runs use `http://localhost:22008`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

One stateless instance is shared by all teams. The service is a dependency-free Node.js `node:http` server (`src/server.mjs`). Idle connections cost a few KB each instead of a worker thread, and every request has hard deadlines (headers within 5 s, the whole request within 10 s), so idle or slow-trickling clients cannot starve other players. Request headers are capped at 16 KiB and open connections at 4000 (Compose raises `nofile` to 8192). Compose also applies CPU, memory, PID and log limits.

Run the unit tests with `node --test` from `src/`.

## Hints

- Compare `kiosk_lane` at issue time with `gate_lane` after presenting the very same signed ticket.
- A single escaped slash is rejected; escape the percent sign too so the issuer signs an opaque separator, then keep that ticket unchanged.

## Author

Anonymous
