# blitzLMS

The user half of the blitzLMS boot2root box: a Next.js "assignment uploader" whose upload/verify/grade flow has a time-of-check/time-of-use bug. You verify a benign archive, then overwrite it with a malicious one under the same name; the grader extracts it without re-checking. A symlink in that archive turns into arbitrary file read as the web user, giving the user flag and the SSH key that sets up [blitzLMS 2](../../misc/blitzlms-2/README.md).

## Challenge Description

- Category: Web
- Difficulty: Medium
- Author: @cane
- Files: None

> It might be pwnable but at least it's better than Brightspace.
>
> Start your team's own instance with the button on this challenge. blitzLMS 2 uses the same instance.

## How It Works

The app lets you upload a `.zip`, "verify" it, and then "grade" it. The three steps live in separate API routes:

- `POST /api/upload` writes the uploaded file to `DATA_DIR/unprocessed_files/<uuid>/<name>` unconditionally, overwriting any existing file with the same name. `recordUpload` adds the name to a small JSON store only if it isn't already there, so a re-upload keeps the name's existing `verified` flag.
- `POST /api/verify` runs `unzip -Z` over the stored file and rejects entries whose name contains `/` or that look like symlinks, then marks the name `verified`.
- `POST /api/grade` extracts the file with `unzip -o` into `DATA_DIR/assignments/<uuid>/` — but only checks that the name is marked `verified`. It never re-inspects the bytes on disk.

That split is the bug: verification is bound to a filename, not to the bytes it checked. You can verify a benign archive and then overwrite it, under the same name, with a malicious one that is never looked at again.

The archive that `grade` finally extracts carries a symlink entry (a Unix symlink stored in the zip) pointing at an absolute path. `unzip -o` recreates the symlink inside the assignments directory, and `GET /assignments/<uuid>?file=<name>` serves files from that directory with `fs.readFileSync`, which happily follows the symlink. The web process runs as `blitz`, so this reads any file `blitz` can read.

Authentication is thin on purpose: the `middleware` only requires that an `auth` cookie exists (any value), and `GET /home` hands out the `session` JWT the API routes check. `POST /api/login` always returns 401 — the login form is a decoy.

## Intended Solve

1. Send any `auth` cookie and `GET /home` to receive a `session` cookie and your `uuid`.
2. Upload a harmless `.zip`, then verify it.
3. Re-upload the same filename, now containing a symlink entry `loot -> /home/blitz/flag.txt`. It stays `verified`.
4. Grade it, then `GET /assignments/<uuid>?file=loot` to read `/home/blitz/flag.txt`.

The same primitive reads `/home/blitz/.ssh/id_rsa`, which is the SSH foothold for blitzLMS 2.

Full writeup: [sol/README.md](sol/README.md).

## Design Notes

This is a boot2root box, so it departs from the non-root `ctf` container template in [CONTRIBUTING.md](../../CONTRIBUTING.md) on purpose:

- It runs sshd (root) and the app (blitz), and the intended path reaches root inside the container via `sudo`. The Compose file therefore omits `read_only`, `tmpfs`/`noexec`, `cap_drop` and `no-new-privileges`, which would break sudo or the writable filesystem the box needs. Docker is the isolation boundary, so it must be deployed one isolated instance per team.
- Each instance generates its own SSH host keys and the `blitz` keypair on first boot (see `src/entrypoint.sh`), kept across restarts. A build-time key would be shared across every team's container, so stealing one team's `id_rsa` could not open another's.
- In the finals the box runs as a per-team instance from CTFd's container plugin: `challenge.yml` is `type: container`, and each team starts its own copy of the `cybltz/blitzlms:finals` image (built on the server by the infra repo from `src/`). The plugin maps container ports 3000 (web) and 22 (SSH) to two ports from 22040–22099. Its `compose.yaml` is only for local testing.

## Layout

- `src/challenge/`: the Next.js app (cane's challenge source)
- `src/Dockerfile`: the production image
- `src/entrypoint.sh`: per-instance SSH identity and flag install at boot
- `src/sqlite-backup-1507a61e.db.zip`: the backup used by blitzLMS 2
- `src/flags/`: the two flag files, mounted read-only at runtime
- `sol/solve.py`: the user-flag solver (also dumps any readable file)
- `sol/README.md`: the writeup

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22032
```

Locally the box exposes the web app on `22032` and SSH on `22033` (SSH is used by blitzLMS 2). The solver prints the user flag in a second or two. To read an arbitrary file instead of the flag, pass its path as a third argument: `python3 sol/solve.py 127.0.0.1 22032 /home/blitz/.ssh/id_rsa`.

## Flag Configuration

Both flags live in `src/flags/` (`user.txt` for blitzLMS, `root.txt` for blitzLMS 2) and are bind-mounted read-only by `compose.yaml`, then installed to `/home/blitz/flag.txt` and `/root/flag.txt` at boot by the entrypoint. For the finals, the infra repo's `cybltz/blitzlms:finals` image copies `src/flags/` to `/run/flags` instead, so the same entrypoint installs them. To rotate, edit the file(s) in `src/flags/`, recreate the local container (`docker compose ... up -d`) or rebuild the finals image, and update `challenge.yml` (user flag, in both `flags` and `extra.flag_prefix`) and `misc/blitzlms-2/challenge.yml` (root flag) to match.
