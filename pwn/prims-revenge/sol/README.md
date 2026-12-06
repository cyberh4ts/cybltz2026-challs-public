# Prims Revenge Writeup

## Overview

`main` is the "great primitivizatinator [TAKE TWO]". Like the original Prims it
hands you two primitives from a menu:

- **option 1 (`arbread`)** reads an 8-byte address and prints the 8 bytes
  stored there, as hex.
- **option 2 (`arbwrite`)** reads an 8-byte address and then writes 8 bytes of
  your choosing to it.

The twist that makes this the "revenge": the menu now loops forever and there
is **no `exit` / `_exit` and no quit path**. The original solve (overwrite a GOT
entry or an exit handler and let the program exit into it) no longer applies —
nothing ever flushes a stream via `exit`, and there is no return to hijack. The
only thing the program keeps doing is reading from `stdin` and writing to
`stdout`, so the solve has to come from the stdio `FILE` structs themselves
(FSOP).

## Leaking libc

The binary is not PIE, so the GOT sits at a fixed address. Read `puts@GOT` with
the arbitrary read and subtract the known offset to get the libc base:

```python
leak = arbread(elf.got["puts"])
libc.address = leak - libc.sym["puts"]
```

The shipped libc is glibc 2.39 (`distrib/libc.so.6`); all offsets come from it.

## Rewriting stdin through its own buffer

With no exit path we drive everything from `stdin` and `stdout`. First point
`stdin`'s buffer base (`_IO_buf_base`, offset `0x38`) at the `_IO_2_1_stdin_`
struct itself:

```python
arbwrite(libc.sym["_IO_2_1_stdin_"] + 0x38, p64(libc.sym["_IO_2_1_stdin_"]))
```

Now the next time the program refills `stdin`, it reads our bytes directly into
`_IO_2_1_stdin_`. We send a crafted `FILE` header (valid `_flags`, read/write
pointers aimed back at the stdin and stdout structs) so that `stdin` stays
usable while we keep feeding it input.

## House of Apple 2 on stdout

Finally, forge `stdout` so its vtable points at `_IO_wfile_jumps` and the flush
routine calls `system` with a command we control. `pwncli`'s helper builds the
struct:

```python
payload = file.house_of_apple2_execmd_when_do_IO_operation(
    libc.sym["_IO_2_1_stdout_"], libc.sym["_IO_wfile_jumps"], libc.sym["system"]
)
```

The menu writes to `stdout` on every iteration (`printf("option > ")`), so as
soon as the forged struct is in place that write runs `system`, and we get a
shell. `cat flag.txt` gives the flag.

## Flag

```text
CYBLTZ2026{bee9662e5540ba718cc648f996613261}
```

## Solve script

See `sol/solve.py` (pwntools + pwncli). Point it at the running instance; it
leaks libc, rewrites `stdin` through its own buffer, forges `stdout`, and drops
to a shell.
