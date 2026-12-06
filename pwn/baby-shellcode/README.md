# baby-shellcode

A warm-up shellcoding challenge. The program maps one page as read, write, and execute, reads your bytes straight into it, and calls it as a function. There is no seccomp filter, so any shellcode runs: open the flag and print it, or pop a shell.

## Challenge Description

- Category: Pwn
- Difficulty: Easy
- Author: @cane
- Files: `distrib/main.c` (the full source; the top of the file carries the exact compile command, `gcc main.c -o main -fPIE -pie`, and nothing else about the build affects the solve)

> your solves in qualifiers were all very impressive! surely something like this will be trivial.
>
> `nc <CHALLENGE_HOST> 22026`

## How It Works

```c
void *addr = mmap(NULL, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC,
                  MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
printf(" > ");
read(0, addr, 0x1000);
((void (*)(void))addr)();   // jump to whatever was read
```

The flag lives in `flag.txt` in the working directory (`/app`). There is no sandbox on the syscalls the shellcode may use.

## Intended Solve

Send shellcode that opens `flag.txt`, reads it, and writes the contents back to stdout. `execve("/bin/sh", ...)` works just as well because the connection is a plain socket. `sol/solve.py` sends an `open`/`read`/`write` payload built with pwntools' `shellcraft`.

```sh
python3 sol/solve.py <CHALLENGE_HOST> 22026
```

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/main.c`: the vulnerable program
- `src/Dockerfile`: builds the binary and serves it over `socat`
- `src/flag.txt`: the real flag (bind-mounted at runtime; keep in sync with `challenge.yml`)
- `sol/solve.py`: the solver
- `distrib/main.c`: the player handout (a copy of `src/main.c`)

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22026
```

## Flag Configuration

The flag lives in `src/flag.txt` (mounted at `/app/flag.txt`) and in `flags` in `challenge.yml`. Change both and restart the container to rotate it.
