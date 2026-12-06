# amazon-warehouse

A glibc 2.39 heap challenge. A warehouse menu stores "boxes" as a linked list of structs and walks them by an attacker-controlled byte offset with no bounds check, writing attacker-controlled data at each stop. That is enough to forge a FILE struct, leak libc, and hijack the stdout vtable for code execution.

## Challenge Description

- Category: Pwn
- Difficulty: Hard
- Author: @cane
- Files: `distrib/amazon` (the compiled binary), `distrib/amazon.c` (its source; the compile command is a comment at the top), `distrib/libc.so.6` and `distrib/ld-2.39.so` (the bundled runtime)

> 7 dollars an hour for this?
>
> `nc <CHALLENGE_HOST> 22029`

## How It Works

A box is three 64-bit fields: `next_box_offset`, `sz`, and a `buf` pointer. One box, `local_box_A`, is a global pinned at a fixed image offset by its own ELF section (`.box_section`); it is the entry point for the walk. The menu:

- **allocate (1)** reads a count, a `next_box_offset`, and a `sz` (capped at `0x2000`), then allocates that many heap boxes, each carrying the attacker-supplied `next_box_offset`/`sz` and a `buf` holding the content you typed.
- **parse all boxes (2)** starts the cursor at `&local_box_A` and loops: `box = (void*)box + box->next_box_offset` — advancing by raw **bytes**, with only a "stop if the offset is negative" check. At each stop, if `box->buf[0] != 'A'` it does `fgets(box->buf, box->sz, stdin)`.
- **delete (3)** frees the most recent heap box.

Because the walk advances by a fully controlled byte offset and then writes your input into whatever `buf`/`sz` the cursor landed on, grooming the heap so the cursor stops on a box you control gives an arbitrary write with a controlled destination and length.

The binary ships its own `libc.so.6` and `ld-2.39.so` (`RUNPATH=.`), so the exploit offsets are fixed regardless of the host.

## Intended Solve

1. Groom the heap with a few allocations and one free so the parse walk lands on memory next to `_IO_2_1_stdout_`.
2. Overwrite stdout's flags with `0xfbad3887` so the next write dumps the stdout buffer and leaks a libc pointer.
3. Walk back onto stdout and write a full House of Apple 2 FILE struct over `_IO_2_1_stdout_` / `_IO_wfile_jumps`, so the next stdout operation runs `system`.

`sol/solve.py` does this end to end and reads the flag.

```sh
python3 sol/solve.py <CHALLENGE_HOST> 22029
```

The libc leak occasionally races with menu output; the solver reconnects and retries until the leak is clean.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/amazon.c`, `src/amazon`: the vulnerable program and its build
- `src/libc.so.6`, `src/ld-2.39.so`: the bundled runtime (pins exploit offsets)
- `src/flag.txt`: the real flag (bind-mounted at runtime; keep in sync with `challenge.yml`)
- `sol/solve.py`: the solver
- `distrib/`: the player handout

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22029
```

## Flag Configuration

The flag lives in `src/flag.txt` (mounted at `/app/flag.txt`) and in `flags` in `challenge.yml`. Change both and restart the container to rotate it.
