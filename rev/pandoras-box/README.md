# pandora's box

A self-unpacking ELF. Running `packed` peels roughly 100 nested layers: each layer creates an anonymous in-memory file (`memfd_create`), writes the next ELF into it, and `execveat`s it, replacing its own process image. The innermost layer finally reads your input, RC4s it, and checks it against a baked ciphertext.

## Challenge Description

- Category: Reverse Engineering
- Difficulty: Medium
- Author: @cane
- Files: `distrib/packed` (the self-unpacking ELF, the only file handed out)

> You've heard of Elf on the Shelf, now get ready for ELF in the ELF in the ELF in the ELF in th...

## How It Works

- Each wrapper layer is tiny: `memfd_create("box")`, `write` the embedded next layer, `execveat(fd, "", ..., AT_EMPTY_PATH)`. Because the image is replaced in place, there are no temp files on disk — the layers only ever exist in memory.
- The chain is ~100 layers deep (hence "just keep unpacking").
- The innermost layer keeps its symbols (`RC4`, `KSA`, `PRGA`, `key`, `enc_flag`). It reads a line, runs RC4 with `key = "just_one_more_layer_bro"`, and compares the result to `enc_flag`. RC4 is symmetric, so `flag = RC4(key, enc_flag)`.

## Intended Solve

1. `strace -f ./packed` shows the `memfd_create` + `execveat` loop — the program unpacks itself.
2. Catch the last `execveat` (e.g. under gdb) and dump `/proc/<pid>/fd/3`: that memfd is the innermost ELF.
3. Read `enc_flag` and `key` from it and RC4-decode.

`sol/solve.py` automates all three steps.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

`src/` regenerates the binary from scratch (needs `gcc`):

```sh
cd rev/pandoras-box/src
python3 generate.py 100 ../distrib/packed   # reads src/flag.txt
```

## Layout

- `src/inner.c`: the innermost RC4 checker (compiled with symbols)
- `src/wrap.c` + `src/blob.S`: the memfd/execveat wrapper, which embeds the previous layer via `.incbin` (compiled stripped)
- `src/generate.py`: bakes `enc_flag = RC4(key, flag)` and wraps the checker N times
- `src/flag.txt`: the flag (keep in sync with `challenge.yml`)
- `distrib/packed`: the player handout
- `sol/solve.py`: the solver
- `sol/README.md`: the writeup

## Deployment

Nothing to deploy; the handout is `distrib/packed`. Check it with the solver:

```sh
python3 sol/solve.py        # prints the flag
```

## Flag Configuration

The flag is in `src/flag.txt` and `challenge.yml`; keep them in sync. After changing `src/flag.txt`, rebuild `distrib/packed` with `generate.py` as above, since the flag is baked into the binary as `enc_flag`.
