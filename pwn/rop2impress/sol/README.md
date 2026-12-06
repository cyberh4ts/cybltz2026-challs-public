# ROP2Impress Writeup

## Overview

`main.c` is tiny. `rop()` reads `0x60` bytes into a `0x50` buffer, so we
overflow by `0x10` and control the saved `rbp` and the return address. The
binary is a no-PIE executable with a writable GOT and no stack canary, and it
ships a `gift()` function full of handy single-byte gadgets. We don't have a
`system` call or a `/bin/sh` string, so the plan is to turn a libc GOT entry
into a libc one-gadget and jump through it.

## The bug and the useful quirk

```c
void rop(void) {
  char buf[0x50];
  read(0, buf, 0x60);      // 0x10-byte overflow: saved rbp + return address
  if (!buf[0]) rop();      // first byte 0 -> recurse instead of returning
  return;
}
```

A single overflow only gives us one saved `rbp` and one return slot, which
isn't enough room for a chain. The `if (!buf[0]) rop();` line is the way out:
send a buffer whose first byte is `0` and the function calls itself, giving us
another read one frame deeper. That lets us stage the attack over two sends and
pivot the stack between them.

## Gadgets

All confirmed with `objdump -d distrib/main`:

- `0x40110c` — `add dword [rbp-0x3d], ebx` (the bytes `01 5d c3`, reused from a
  `mov [rip+...], 1` instruction)
- `0x40112a` — `pop rbx ; ret`
- `0x40110d` — `pop rbp ; ret`
- `0x40112c` — `pop rsp ; ret` (stack pivot, from `gift()`)
- `0x401012` — `add rsp, 0x8 ; ret` (from `_init`)

The star is the add gadget. Because the GOT is writable, we can patch
`read@GOT` in place: after the first real `read()` call its GOT entry holds the
libc address of `read`, and adding a constant delta to it rewrites it to point
at a one-gadget.

## The chain

1. **First send** (first byte `0`, so `rop()` recurses):
   - `pop rbx` → `rbx = one_gadget - read` (the libc offset between a one-gadget
     and `read`),
   - `add [rbp-0x3d], ebx` with `rbp` arranged so `rbp-0x3d == read@GOT`, which
     turns `read@GOT` into the one-gadget address,
   - `pop rsp` → pivot the stack onto `read@GOT`.
2. **Second send** (first byte non-zero, so `rop()` returns and the chain
   fires): refill the frame and land on the patched `read@GOT`, nudging `rsp`
   with `add rsp, 0x8` so a one-gadget's stack constraints are satisfied. The
   one-gadget runs `execve("/bin/sh", ...)` and we get a shell.

```
$ cat flag.txt
CYBLTZ2026{5b7a9a9e58ee843e5909d3f00c5f90b639838af76d5f3358b955ed538fb813c2}
```

## Flag

```text
CYBLTZ2026{5b7a9a9e58ee843e5909d3f00c5f90b639838af76d5f3358b955ed538fb813c2}
```

## Solve script

See `sol/solve.py` (pwntools). It leaks nothing — the GOT-add trick means we
never need a libc leak, only the fixed `one_gadget - read` offset for the
bundled `libc.so.6`. The one-gadget index may need adjusting for a different
libc build; the script's second stage waits on an `input()` prompt so you can
attach a debugger before it sends.
