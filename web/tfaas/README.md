# TF-RCEaaS

"Task Files as a Service": a tiny Flask app that lets you upload a file and, separately, asks the server to copy an arbitrary path, mark it executable, run it, and hand back its stdout. The intended solve is a `/proc`-based upload race that turns an in-flight upload into an executable the runner will launch.

## Challenge Description

- Category: Web
- Difficulty: Hard
- Author: @cane
- Files: `distrib/tfaas.zip` (the full source: `app.py`, `templates/`, `static/`, and a placeholder `flag.txt`; its `Dockerfile` is a simplified one for player reference and does not match production)

> YC 2026 btw (14 million seed round)
>
> `http://<CHALLENGE_HOST>:22028`

Players get the full source as a handout and must recover the flag from the hosted instance.

## How It Works

The app exposes two routes. `/` accepts a multipart file upload, saves it to `/tmp` under a random UUID name, and deletes it 5 seconds later. `/load?cmd=<path>` copies the file at `<path>` into a fresh `/tmp` path, `chmod +x`es it, executes it, and returns its stdout. The flag lives at `/app/flag.txt`, which the `cat`-only `/load` output cannot read on its own — the payload has to be a program the server runs.

`/load` runs whatever path it is given, but an attacker cannot predict the random `/tmp` UUID an upload receives, and uploads are deleted after 5 seconds anyway. The path that is both attacker-controlled and predictable is in `/proc`: while a large multipart upload is still being received, werkzeug spills the uploaded part to a temporary file (its `SpooledTemporaryFile` rolls over to disk past a 500 KB threshold) that the worker process keeps open. That open file is reachable at `/proc/<worker_pid>/fd/<n>` for as long as the upload hangs, so a slow upload plus a race on `/load` against those `/proc` paths copies and executes the attacker's file. The payload is a shell script that `cat`s the flag.

## Intended Solve

1. Start a multipart `POST /` over a raw socket with a `Content-Length` far larger than what is sent, so the request never finishes.
2. Send the payload (a shell script that runs `cat /app/flag.txt`, padded past 500 KB so werkzeug spills it to disk) as the first bytes of the part, then trickle the upload to keep it alive.
3. While it hangs, request `GET /load?cmd=/proc/<pid>/fd/<n>` across a range of worker PIDs and FDs until one hits the live descriptor and returns the flag.

`sol/solve.py` does this, with `sol/solve.sh` as the payload.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

If the source changes, rebuild `distrib/tfaas.zip` with the new `app.py`, `templates/` and `static/`, keeping the zip's own simplified `Dockerfile` and placeholder flag. Never copy `src/flag.txt` or the production `Dockerfile` into it.

## Layout

- `src/app.py`: the Flask app (upload and `/load` routes)
- `src/templates/`, `src/static/`: the page templates and background image
- `src/requirements.txt`: pinned Python dependencies
- `src/Dockerfile`: the production image
- `src/flag.txt`: the real flag (bind-mounted at runtime; keep in sync with `challenge.yml`)
- `biome.json`: keeps Biome off the Jinja templates
- `sol/solve.py`: the solver
- `sol/solve.sh`: the padded payload the solver uploads
- `sol/README.md`: the writeup
- `distrib/tfaas.zip`: the player handout

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22028
```

The solver is a timing race, so it retries internally and may need a second run under load.

The app is served by gunicorn with 8 workers. One detail is load-bearing and differs from every other challenge: the challenge legitimately execs a file out of `/tmp`, so the `/tmp` tmpfs is mounted **`exec`** (not the usual `noexec`). Without it, `/load` can never run anything and the challenge is unsolvable.

### Troubleshooting

```sh
docker compose logs --tail=200 chall
```

## Flag Configuration

The flag lives in `src/flag.txt` (mounted at `/app/flag.txt`) and in `flags` in `challenge.yml`. Change both and restart the container to rotate it. The handout's `flag.txt` is a placeholder (`CYBLTZ2026{fake_flag}`) and does not need to change.
