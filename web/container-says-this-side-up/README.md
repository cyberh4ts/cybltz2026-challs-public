# Container Says This Side Up

The port desk renders a container manifest as a trimmed HTML card, but the same `/manifest` URL also serves a JSON representation that includes the sealed booking reference. Ask for `Accept: application/json`, read `_sealed_booking_ref`, and submit it to `/release`.

## Challenge Description

Category: Web

A public manifest preview omits a sealed field. Release the container to recover its record.

The only participant download is `distrib/sample_manifest.json`, a training sample whose booking reference is explicitly marked not sealed.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. Before deployment, publish the instance URL in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public host. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

## Running the Service

Local Compose runs use `http://localhost:22010`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

One stateless instance is shared by all teams. The service is a dependency-free Node.js `node:http` server (`src/server.mjs`). Idle connections cost a few KB each instead of a worker thread, and every request has hard deadlines (headers within 5 s, the whole request within 10 s), so idle or slow-trickling clients cannot starve other players. Request headers are capped at 16 KiB, request bodies at 64 KiB, and open connections at 4000 (Compose raises `nofile` to 8192). Compose also applies CPU, memory, PID and log limits.

Run the unit tests with `node --test` from `src/`.

## Hints

- The manifest has more than one representation. Ask for `Accept: application/json` and compare it with the HTML card.

## Author

Anonymous
