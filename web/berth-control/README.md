# Berth Control

The staging importer fetches a manifest by URL and validates only the _initial_ host (`public.afterlight.local`). Its HTTP client follows a 302 without re-checking the next hop, so a public open-redirector can bounce the request to the internal `berth-api` service and return a record that is never exposed directly. Part 2 of the Container Says This Side Up → Berth Control sequence.

## Challenge Description

Category: Web

The berth desk imports manifests by URL. Bring the sealed booking reference from Container Says This Side Up and make a public source reveal an internal berth record.

An operator memo taped to the desk reads: "The training redirector remains at `http://public.afterlight.local:8080/redirect?next=...`. Internal berth records must never be exposed directly."

There are no participant downloads. This challenge gates on Container Says This Side Up in CTFd: players need the sealed booking reference from Part 1 to use the importer.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`. Before deployment, publish the instance URL in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public host. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

## Running the Service

Local Compose runs use `http://localhost:22011`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

Two services share one image: the public `chall` desk (published, also answering on the `public.afterlight.local` network alias) and an internal `berth-api` (`expose`d on the Compose network only, never published). The desk's own alias is what makes the open-redirect reachable; the internal record is only obtainable through it. Both are dependency-free Node.js `node:http` servers with hard header/request deadlines, so idle or slow-trickling clients cannot starve other players; the importer's outbound fetch is bounded to 3 redirects and a 3 s timeout. One shared instance serves all teams. Compose also applies CPU, memory, PID, file-descriptor and log limits.

Run the unit tests with `node --test` from `src/`.

## Hints

- The importer only validates the first URL. Watch each hop of the public redirector; the URL checked first may not be the URL finally fetched.
- Point the redirector at the internal berth record, then claim with the release record it returns.

## Author

Anonymous
