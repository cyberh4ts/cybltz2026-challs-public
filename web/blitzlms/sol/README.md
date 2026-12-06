# blitzLMS Writeup

## Overview

The user flag of the blitzLMS box comes from a TOCTOU (time-of-check/time-of-use) bug in the Next.js upload flow. Verification is tied to a filename rather than to the bytes it inspected, so you verify a harmless zip and then overwrite it with a malicious one under the same name. The malicious zip holds a Unix symlink, which the grader extracts and then reads through — arbitrary file read as the `blitz` web process.

## Recon

`middleware.js` redirects to `/login` unless an `auth` cookie is present — but any value passes, and `POST /api/login` always 401s, so the form is a decoy. `GET /home` sets a `session` JWT and shows your `uuid`. The real surface is upload → verify → grade.

## The bug

Verification is tied to a filename, not to the bytes it inspected:

- `POST /api/upload` writes `unprocessed_files/<uuid>/<name>` and overwrites on re-upload; the store keeps an existing name's `verified` flag.
- `POST /api/verify` runs `unzip -Z`, rejects `/` in names and symlinks, then marks the name verified.
- `POST /api/grade` only checks the `verified` flag, then runs `unzip -o`. It never re-reads the bytes.

So verify a benign zip, then overwrite it (same name, still "verified") with one `grade` will extract blindly. Put a Unix symlink in that second zip: `unzip -o` recreates it, and `GET /assignments/<uuid>?file=<name>` reads through it with `fs.readFileSync` as `blitz`.

## Exploit

The script gets a session, uploads and verifies a harmless zip, re-uploads a `loot -> /home/blitz/flag.txt` symlink under the same name, grades it, and downloads `loot`. The same read grabs `/home/blitz/.ssh/id_rsa` for blitzLMS 2.

## Flag

```text
CYBLTZ2026{z1psl1ppin_thru_my_f1ng3rs_all_th3_t1me}
```

## Solve Script

[`solve.py`](solve.py) automates the whole chain with only the Python standard library:

```sh
python3 solve.py <CHALLENGE_HOST> 22032
```

Pass a file path as a third argument to read an arbitrary file instead of the flag, for example `python3 solve.py <CHALLENGE_HOST> 22032 /home/blitz/.ssh/id_rsa`.
