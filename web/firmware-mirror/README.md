# Firmware Mirror

A router vendor's "complete firmware archive" is a single 238 GiB zip on a mirror throttled to 512 KB/s per connection, about six days for a full download. Somewhere in the middle is a factory provisioning config holding the flag. The server supports HTTP range requests, and a zip keeps its table of contents (the central directory) at the end. So players fetch the tail, find the one file that isn't firmware, and fetch just its bytes. This is the same trick `partialzip` uses to pull single files out of multi-gigabyte iPhone firmware downloads.

## Challenge Description

- Category: Web
- Difficulty: Easy
- Author: @commit2main
- Files: None

> Pablo Eldo Networks keeps every firmware build it has shipped since 2009 in one 238 GiB zip on a community mirror.
>
> Rumours on Twitter say a factory provisioning config, with the support password every unit ships with, was packed into the archive. Time to hack the school Wi-Fi?
>
> `http://<CHALLENGE_HOST>:22022/pub/firmware/`

## How It Works

`src/server.py` serves a directory listing at `/pub/firmware/` with a `README.txt` and the archive, honours `Range` requests on the archive, and throttles archive downloads (see the bandwidth knobs under Deployment).

The archive is never written to disk. `src/archive.py` lays out about 6,900 entries (firmware images whose bytes are a repeating pseudo-random block, plus deflated release notes) and assembles any requested byte range on the fly. All CRCs and ZIP64 offsets are real, so `zipfile`, `remotezip` and `unzip-http` accept it.

## Intended Solve

1. `curl -I` the archive: `Content-Length: 255712634560` and `Accept-Ranges: bytes`.
2. Fetch the last ~1 KB: the end-of-central-directory record, then the ZIP64 record it points to, give the central directory's offset and size (about 650 KB).
3. Fetch the central directory. Every entry is `<year>/<model>/<version>/` with a `.bin` and `RELEASE_NOTES.txt`, except `2017/PE-3200/3.1.0/provisioning/factory.cfg`.
4. Fetch that entry's local header to find where its data starts, fetch the compressed bytes, inflate them, and read `admin_password`.

`remotezip -l <url>` and `remotezip <url> <path>` (or `unzip-http`) do steps 2–4 in one command each, and the second hint names `remotezip`. That is fine for an easy challenge: the solver still has to see that the zip can be read remotely. `partialzip` (v6) is not a practical route here: it sends a new range request to the end of the file for every entry, so at this rate limit listing the archive would take hours.

Full writeup: [sol/README.md](sol/README.md).

## Shortcuts Considered

| Route                                  | Why it fails                                                                                      |
| -------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Full download                          | Six days at 512 KiB/s, and each response is cut off after 120 s.                                  |
| `curl \| bsdtar` streaming extraction  | Must stream through ~104 GiB to reach the leak.                                                   |
| Grabbing the last N bytes and grepping | The tail holds only names; the leak is ~134 GiB from the end and deflated.                        |
| Grepping raw ranges for `CYBLTZ`       | The flag only exists deflated.                                                                    |
| Sampling local headers by offset       | Works, but it's harder than the intended route and still needs range requests plus zip knowledge. |

## Layout

- `src/server.py`: the HTTP server (directory listing, range requests, rate limiting)
- `src/archive.py`: builds the in-memory archive layout from the flag and serves byte ranges of it
- `src/Dockerfile`: the production image
- `tests/test_archive.py`: checks the archive layout
- `sol/solve.py`: the solver
- `sol/factory.cfg`: the extracted config, as players should recover it
- `sol/README.md`: the writeup

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py http://127.0.0.1:22022
```

The site is at `http://127.0.0.1:22022/pub/firmware/`, and the solver prints the flag in about a second.

`tests/test_archive.py` checks that Python's `zipfile` accepts the layout and CRCs, and that the leak stays mid-archive. Run `uvx pytest -q tests`.

### Bandwidth knobs

All of these are in the compose file:

- `RATE_BYTES_PER_SEC` (512 KiB/s) is the per-connection speed.
- `MAX_ACTIVE_REQUESTS` (48) caps concurrent archive responses over 1 MiB; extra ones get `503` with `Retry-After`.
- `MAX_SMALL_REQUESTS` (64) is a separate pool for responses up to 1 MiB, which covers every request the intended solve, `remotezip` and `unzip-http` make. Download managers hogging the large pool therefore can't lock solvers out.
- `MAX_RESPONSE_SECONDS` (120) cuts off any single response, so a few full downloads can't hold every slot.

Worst-case egress is the speed times both pools, about 56 MiB/s, but reaching it takes over a hundred parallel downloads. The intended solve moves under 1 MiB in total.

Every team shares the venue IP, so nothing is limited per IP.

## Flag Configuration

The flag is the `FLAG` environment variable in `compose.yaml`. The archive is generated in memory at startup from it, so changing the flag needs only a container recreate (`docker compose up -d`; a plain `restart` keeps the old environment), plus updating `challenge.yml` and the copy of the extracted config in `sol/factory.cfg`.
