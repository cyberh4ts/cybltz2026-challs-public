# Port Authority Writeup

## Overview

Port Authority is the capstone of the Container Says This Side Up → Berth Control → Port Authority
sequence. The label pipeline has three services: a public **web** desk that stages HMAC-signed
manifests, an internal **api** that imports them into a job queue, and a **worker** that renders
each label with a small C `label_renderer`. The flag is a clearance token the worker holds.

Two things combine into the solve:

1. The web `/preview` endpoint is a server-side request previewer — the pivot that reaches the
   internal `api:9000`, which is otherwise unreachable.
2. The `profile` field of a manifest is **percent-alias-encoded** at the desk, the importer decodes
   **one** layer (and rejects raw/single-encoded traversal), and the renderer decodes **one more**
   and only prefix-checks the result. A **double-encoded** profile therefore reaches the renderer as
   a real path traversal, and the renderer prints the bytes of the file it tried to open into the
   job trace.

## Reconnaissance

The operations memo in the description says drafts are staged on the public portal, imported by reference
into the internal cargo queue at `api:9000`, and that failed renders attach diagnostics to the job
trace. The portal's own `/preview?url=` fetches arbitrary http(s) resources — so we reach the
internal API through it:

```
$ curl -s 'http://127.0.0.1:22012/preview?url=http%3A%2F%2Fapi%3A9000%2Fv1%2Finfo'
{"links":{"health":"/health","job_events":"/v1/jobs/<job_id>/events?trace=<job-trace>","job_status":"/v1/jobs/<job_id>","legacy_manifest_import":"/v0/import?src=<manifest-url> (retired)","manifest_import":"/v1/import?src=<manifest-url>", ...}}
```

The API self-describes the import and trace endpoints.

## Staging a manifest

Staging a draft requires the Berth Control release record (`BR42-…`, carried from Part 2) in the
`X-Release-Record` header; a wrong value is refused:

```
$ curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:22012/manifest/preview \
    -H 'Content-Type: application/json' \
    -d '{"cargo":"x","destination":"y","profile":"standard.label","release_record":"nope"}'
403
```

A valid stage returns an `internal_manifest_url` (`http://web:8080/uploads/<id>.json`) that the API
will fetch. The desk alias-encodes the profile (`.`→`%2e`, `/`→`%2f`, `\`→`%5c`) and signs the
result, so we never need the signing key.

## Why single-encoding fails

Reversing the shipped `label_renderer` (ELF in `distrib/`) shows it `decode_alias`-es the profile
once more and then only checks that the result _begins with_ the trusted profile root before
`fopen`. The importer already decodes one layer and rejects `..`, `/`, `\`. So a single-encoded
traversal is caught at the API:

```
# profile = %2e%2e%2fproc%2fself%2fenviron  (single-encoded) imported via /preview
{"error":"profile failed canonical-name policy"}
```

## The double-encoded traversal

Encoding the traversal **twice** keeps it opaque through the desk and the importer, and the renderer
decodes the final layer into real `../`:

- desk sign → importer `unquote` once → stored `%2e%2e%2f…` (no literal `..`/`/`, passes policy)
- worker → `label_renderer` `decode_alias` once → `../../../proc/self/environ` → `fopen` traverses

A failed render dumps the first bytes of the opened file into the trace. Leaking the worker's own
environment first (the hint "one traversal at a time"):

```
renderer: first bytes: CLEARANCE_MANIFEST=/run/secrets/clearance/fd1ad8b272072786/manifest.PATH=/usr/local/bin:...
```

That names a clearance manifest. Traverse to **it** next, and it reveals the randomized final token
path (`final_path=/run/secrets/clearance/<hex>/token-<hex16>`). Traverse to **that**, and the trace
contains the flag. (`token-retired` and the training canary `PA-…-NOT-FINAL` are decoys and satisfy
nothing.)

## Flag

```
CYBLTZ2026{7h3_r3nD3r3r_7ru573d_7h3_pr0f1l3}
```

## Why it works

Each layer of the pipeline sanitizes against the representation _it_ sees, but no layer owns the
final decode: the importer trusts that one `unquote` is enough, and the renderer trusts a
`strncmp` prefix instead of resolving the path. The double-encoding slips the traversal between the
two decoders. The fix is to canonicalize the path once, in one place, and reject anything that
escapes the profile root after full resolution.

## Solve script

`solve.py` runs the whole chain through the `/preview` pivot — leak `environ`, read the clearance
manifest, read the final token — and carries the Berth Control record (pass `--release-record`, or
let it derive the record live from Parts 1 and 2):

```
$ python3 sol/solve.py http://127.0.0.1:22012 --release-record BR42-A13428DC7E9AAD8EFBFAB5D1
[*] queued job 5d8664d141b7 trace=dock-20261009-346b824d
[*] leaked clearance manifest: /run/secrets/clearance/fd1ad8b272072786/manifest
[*] queued job 1db7e5e4c72c trace=dock-20261009-686e494a
[*] recovered final clearance path: /run/secrets/clearance/fd1ad8b272072786/token-565aa90501401990
[*] queued job 440ebf75d566 trace=dock-20261009-cece880d
CYBLTZ2026{7h3_r3nD3r3r_7ru573d_7h3_pr0f1l3}
```
