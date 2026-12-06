# Prims Writeup

## Overview

`main` is the "great primitivizatinator". It loops on a menu that hands you two
primitives directly:

- **option 1 (`arbread`)** reads an 8-byte address from you and prints the 8
  bytes stored there, as hex.
- **option 2 (`arbwrite`)** reads an 8-byte address and then writes 8 bytes of
  your choosing to it.

Anything other than `1` or `2` falls through to `exit(0)`. So we have a clean
arbitrary read and arbitrary write, as many times as we like, and a way to
trigger process exit on demand. That is more than enough.

## Leaking libc

The binary is dynamically linked, so its GOT holds resolved libc addresses.
Read `puts@GOT` with the arbitrary read and subtract the known offset of `puts`
to recover the libc base:

```python
leak = arbread(elf.got["puts"])
libc.address = leak - libc.sym["puts"]
```

The shipped libc is glibc 2.39 (`distrib/libc.so.6`), so all the offsets come
straight from that file.

## Getting a shell

There is no call to `system` and no `win` function, but we have an arbitrary
write and a clean `exit(0)` path. On exit, glibc flushes every open stdio
stream, which calls a function pointer out of each `FILE`'s vtable. That is the
setup for **House of Apple 2**: forge the `_IO_2_1_stderr_` FILE struct so its
vtable points at `_IO_wfile_jumps`, and arrange the struct so the flush ends up
calling `system` with a command we control.

`solve.py` builds that struct with pwncli's helper and writes it over
`_IO_2_1_stderr_` eight bytes at a time with the arbitrary write:

```python
file = io_file.IO_FILE_plus_struct()
payload = file.house_of_apple2_execmd_when_do_IO_operation(
    libc.sym["_IO_2_1_stderr_"], libc.sym["_IO_wfile_jumps"], libc.sym["system"]
)
for i in range(0, 0xE0, 0x08):
    arbwrite(libc.sym["_IO_2_1_stderr_"] + i, payload[i : i + 0x08])
```

Then send a menu choice that is neither `1` nor `2`. That hits `exit(0)`, the
stream flush fires the forged vtable, and we land in `system` with a shell.
`cat flag.txt` gives the flag.

## Flag

```text
CYBLTZ2026{c10aafab12aff2a722e312825dfdb78055453e481ca4bf0d1613fc04134b768d}
```

## Solve script

See `sol/solve.py` (pwntools + pwncli). Point it at the running instance and it
leaks libc, overwrites `_IO_2_1_stderr_`, and drops to a shell.
