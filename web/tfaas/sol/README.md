# TF-RCEaaS Writeup

## Overview

The app offers two endpoints:

- `POST /` — upload a file; it is saved to `/tmp/<uuid>` and deleted after 5 seconds.
- `GET /load?cmd=<path>` — copy `<path>` to a fresh `/tmp/<uuid>`, `chmod +x` it, run it, and return its stdout.

`/load` is arbitrary command execution by design: it runs any file you can point it at. The flag is at `/app/flag.txt`, so it is not enough to make `/load` read a file — its output is the program's stdout, so the program we run has to read and print the flag itself. The problem is getting our own bytes to a path `/load` can reach.

## Why the obvious paths don't work

The upload route writes to `/tmp/<uuid4>`. We never learn that name (the response only flashes "File uploaded successfully"), and the file is unlinked 5 seconds later, so guessing the UUID in time is hopeless. Pointing `/load` at a path we control some other way is the real question.

## The /proc race

The opening is in how werkzeug buffers uploads. A multipart part is read into a `SpooledTemporaryFile`, which keeps small uploads in memory but **rolls over to a real file on disk once it exceeds ~500 KB**. While the request body is still being received, that spilled file is open in the gunicorn worker handling the request, so it appears as a file descriptor:

```
/proc/<worker_pid>/fd/<n>
```

That path is stable, readable, and — crucially — exists for exactly as long as we keep the upload in flight. So the plan is:

1. Open a raw socket and start a multipart `POST /` with a `Content-Length` far larger than what we actually send, so the server keeps waiting for more body and never finishes the request.
2. Send our payload (padded past the 500 KB spool threshold so werkzeug writes it to disk, not memory) as the first bytes of the part, then trickle the upload to keep it alive.
3. While it hangs, hammer `GET /load?cmd=/proc/<pid>/fd/<n>` across a range of worker PIDs and FDs. When we hit the live descriptor, `/load` copies our bytes out, marks the copy executable, runs it, and returns its stdout.

The payload (`solve.sh`) is simply:

```sh
#!/bin/bash
cat /app/flag.txt
```

padded with a comment block past 500 KB so it lands on disk rather than staying in memory (an in-memory spool has no `/proc/.../fd` entry to copy).

## The exec-from-/tmp requirement

Worth calling out for anyone deploying this: `/load` copies the target into `/tmp` and executes it there. The hardened `compose.yaml` therefore mounts the `/tmp` tmpfs **`exec`**, unlike the `noexec` default used by other challenges. With `noexec`, every `/load` call silently returns `ERR` and the challenge is unsolvable — this is the one hardening knob that must be relaxed for this challenge.

## Running the solver

```bash
python3 sol/solve.py 127.0.0.1 22028
```

The solver opens the hanging upload, then races `/load` over worker PIDs 5–20 and FDs 3–25 for a 20-second window, retrying the whole attempt up to 10 times. It is a genuine timing race against 8 workers, so a run occasionally finds no descriptor in time and prints `no flag recovered; re-run`; running it again lands it. Against the local instance it returns:

```
CYBLTZ2026{pr0c_pr0c_pr0c_s4hur}
```

## Challenge boundary

The intended path is the `/proc` upload race. The hardening closes the easier escapes: the container is read-only and runs as a non-root `ctf` user with all capabilities dropped and `no-new-privileges`, so winning `/load` gives code execution only as `ctf`, which can read the bind-mounted flag but not escalate. The flag is mounted read-only, and resource limits (PID, memory, CPU) bound the damage a flood of hung uploads can do.
