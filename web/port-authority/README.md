# Port Authority

The capstone of the Container Says This Side Up → Berth Control → Port Authority sequence. The label pipeline spans three services: a public web desk that stages HMAC-signed manifests, an internal job API, and a worker that renders labels with a small C `label_renderer`. The profile name is percent-alias-encoded at the desk, the importer resolves one encoding layer (rejecting raw/single-encoded traversal), and the renderer decodes one layer more and trusts a prefix check — so a **double-encoded** profile reaches the renderer as a path traversal and the job trace leaks the attempted file contents. Chained with the web `/preview` SSRF to reach the internal API, this recovers the clearance token the worker holds.

## Challenge Description

Category: Web

The port's label pipeline sometimes assigns cargo to the wrong vessel. Bring the Berth Control release record and recover the final clearance token.

An operations memo was pinned to the portal:

> The public portal may preview remote label resources while operators prepare a shipment.
>
> Manifest drafts can be staged on the public portal and then imported by reference into the internal cargo queue. Operators should record the job trace shown by the internal system because failed render diagnostics are attached to that trace.
>
> Label profiles are maintained by the cargo automation team. If a profile fails to render, the worker stores the renderer event stream with the job record so operators can diagnose bad manifests later.
>
> Migration note: the cargo job API answers at api:9000 on the internal network. Its /v1/info record lists the active import and trace endpoints. The staging desk now requires the release record from Berth Control before it will sign a draft.
>
> Training manifests may still contain old clearance canaries such as PA-TRAINING-CLEARANCE-CANARY-NOT-FINAL. Those values are not final cargo tokens.
>
> Do not give customers direct access to the internal job API.

Participant downloads are in `distrib/`: the compiled `label_renderer` (plus its `.sha256`) and `sample_manifest.json`. This challenge gates on Berth Control in CTFd: the staging desk requires the Berth Control release record.

## Flag Configuration

The flag is set in `compose.yaml` (`FLAG`, on the `worker`); keep it in sync with `challenge.yml`. `MANIFEST_SIGNING_KEY` is shared by `web` and `api` and is set in `compose.yaml`; it only binds desk-staged manifests (players never need it), so a fixed value is fine. `RELEASE_RECORD` must match the value Berth Control issues. Before deployment, publish the instance URL in the challenge description in CTFd, replacing `<CHALLENGE_HOST>` with the available public host. Keep the challenge hidden until then. To run it:

```sh
docker compose up --build
```

## Running the Service

Local Compose runs use `http://localhost:22012`. Set `CHALLENGE_BIND_IP` externally to change the bind address; see the root `PORTS.md` for allocations.

Three services run on two networks. Only `web` is published; `api` and `worker` stay on an `internal: true` Docker network and are never reachable by players directly — the solve reaches the API through the web `/preview` SSRF. The public `web` service is a dependency-free Node.js `node:http` server with hard header (5 s) and request (15 s) deadlines, so idle or slow-trickling clients cannot starve other players; request headers are capped at 16 KiB, manifest drafts at 4 KiB, and open connections at 4000 (Compose raises `nofile` to 8192). `api` and `worker` are small Python services (Flask/waitress and a render loop); all three run non-root, read-only, with CPU/memory/PID/log limits. Staged manifests and render jobs expire after 6 hours and capacity never deletes another team's live draft.

Run the web unit tests with `node --test` from `src/web/`.

## Hints

- A failed label render stores attempted file paths in the job trace; the renderer decodes the profile once more than the importer, so apply the profile transformation one traversal at a time.

## Author

Anonymous
