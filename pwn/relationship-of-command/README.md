# relationship-of-command

A glibc 2.39 heap challenge. A small command-builder menu frees its working chunk without clearing the pointer, so the same allocation can be freed and reused repeatedly. That use-after-free is enough to overlap the program's own objects, leak libc, and hijack the FILE vtable for code execution.

## Challenge Description

- Category: Pwn
- Difficulty: Hard
- Author: @cane
- Files: `distrib/main` (the compiled binary), `distrib/main.c` (its source; the compile command is a comment at the top), `distrib/libc.so.6` and `distrib/ld-linux-x86-64.so.2` (the bundled runtime)

> sacrifice on railroad tracks // freight train coming
>
> `nc <CHALLENGE_HOST> 22027`

## How It Works

The menu keeps one global `chunk` pointer and a `main_command` object:

- `m` reads a 16-bit size, allocates `chunk`, and reads your content starting at `chunk+0x10` (so the tcache fd/key bytes are never touched by content).
- `f` does `free(chunk)` and **never nulls it** — repeated `f` is a double-free, and `chunk` keeps pointing into freed memory.
- `i` allocates three `Command` objects (`0x230` chunks); `main_command` holds `input` and `output` pointers.
- `l` prints `input` and `output` with `%s` — a built-in leak primitive.
- `w` writes `0x200` bytes into `main_command->output->command`.

The binary ships its own `libc.so.6` and `ld` (`RUNPATH=.`), so the exploit offsets are fixed regardless of the host.

## Intended Solve

1. Groom the tcache with the double-free so a later allocation overlaps `main_command`.
2. Free `main_command` while it is still referenced and read a libc pointer out of it with `l`.
3. Reclaim the overlapping chunk, point `output` at `_IO_2_1_stdout_`, and use `w` to write a forged FILE struct — a House of Apple 2 that runs `system` on the next stdout operation.

`sol/solve.py` does this end to end and reads the flag.

```sh
python3 sol/solve.py <CHALLENGE_HOST> 22027
```

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/main.c`, `src/main`: the vulnerable program and its build
- `src/libc.so.6`, `src/ld-linux-x86-64.so.2`: the bundled runtime (pins exploit offsets)
- `src/flag.txt`: the real flag (bind-mounted at runtime; keep in sync with `challenge.yml`)
- `sol/solve.py`: the solver
- `distrib/`: the player handout

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22027
```

## Flag Configuration

The flag lives in `src/flag.txt` (mounted at `/app/flag.txt`) and in `flags` in `challenge.yml`. Change both and restart the container to rotate it.
