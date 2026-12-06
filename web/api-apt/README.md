# API-APT

A black-box web challenge: an "APT" C2 backend hidden behind nginx. Chaining a leaked virtual host, a JWT role check, a pickle allow-list that still lets SQL injection through, and an admin-only command console gets you code execution and the user flag. Rooting the same box for the root flag is the separate **API-APT 2** challenge (`misc/api-apt-root`).

## Challenge Description

- Category: Web
- Difficulty: Hard
- Author: @cane
- Files: None

> A new APT is on the loose...
>
> Start your team's own instance with the button on this challenge. API-APT 2 uses the same instance.

## How It Works

- The default page is a ransomware note that leaks a hidden vhost, `0956541ed4e90c2232039153bfe8f4ed398dea8a.hacked`. The API only answers when that is the `Host` header; everything else gets the note.
- `GET /api/routes` lists the API. `POST /api/install_rat` mints a `victim` JWT.
- `POST /api/fingerprint` (any valid JWT) base64-decodes a **pickle**. Dangerous opcodes (`GLOBAL`, `REDUCE`, `STACK_GLOBAL`, `BUILD`, …) are rejected, so there is no pickle RCE — but the resulting dict's string values are f-string-spliced straight into an `INSERT`, so a plain (opcode-safe) dict with a crafted value is **SQL injection**. The 500 handler returns the DB error, enabling error-based extraction.
- `POST /api/console` requires `role == "admin"` and runs `subprocess.run(cmd, shell=True)`. The seeded `admin` JWT is stored in the `JWTs` table, so leaking it via the SQLi gives admin, hence RCE as `legion`.

## Intended Solve

1. Read the landing page, grab the `.hacked` vhost, and talk to `/api` with that `Host`.
2. `install_rat` for a victim JWT, then use `fingerprint` with an opcode-safe pickled dict whose first field is an `updatexml()` error-based payload to leak the stored `admin` JWT 31 bytes at a time.
3. Use the admin JWT on `/api/console` to run commands and read `/home/legion/user.txt`.

Full writeup: [sol/README.md](sol/README.md).

## Design Notes

This is a boot2root box (nginx + FastAPI/uvicorn + MariaDB in one container), so it departs from the non-root `ctf` container template in [CONTRIBUTING.md](../../CONTRIBUTING.md) on purpose:

- It runs nginx and MariaDB as root and the app as `legion`, with `sudo` intact; the intended root path (`misc/api-apt-root`) escalates inside the container. The Compose file therefore omits `read_only`, `tmpfs`/`noexec`, `cap_drop` and `no-new-privileges`, which would break sudo or the writable filesystem the box needs. Docker is the isolation boundary, so it must be deployed one isolated instance per team.
- In the finals the box runs as a per-team instance from CTFd's container plugin: `challenge.yml` is `type: container`, and each team starts its own copy of the `cybltz/api-apt:finals` image (built on the server by the infra repo from `src/`) on a port from 22040–22099. Its `compose.yaml` is only for local testing.

## Layout

- `src/challenge/app.py`: the FastAPI backend (the whole web attack surface)
- `src/nginx/nginx.conf`: the landing page + hidden API vhost
- `src/db/init.sql`: the `JWTs` and `fingerprints` schema
- `src/entrypoint.sh`: starts MariaDB, nginx and uvicorn, and installs the flags at boot
- `src/flags/`: the two flag files, mounted read-only at runtime (user flag here; root flag is for `misc/api-apt-root`)
- `sol/solve.py`: the solver

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22031
```

Local runs listen on `127.0.0.1:22031`. The solver needs `requests` and prints the user flag.

## Flag Configuration

Both flags live in `src/flags/` (`user.txt` for API-APT, `root.txt` for API-APT 2) and are bind-mounted read-only by `compose.yaml`, then installed to `/home/legion/user.txt` and `/root/root.txt` at boot by the entrypoint. For the finals, the infra repo's `cybltz/api-apt:finals` image copies `src/flags/` to `/run/flags` instead, so the same entrypoint installs them. To rotate, edit the file(s) in `src/flags/`, recreate the local container (`docker compose ... up -d`) or rebuild the finals image, and update `challenge.yml` (user flag, in both `flags` and `extra.flag_prefix`) and `misc/api-apt-root/challenge.yml` (root flag) to match.
