# Eight Registers, No Compiler Writeup

## Overview

The handout is three small bytecode images for a machine nobody gave us an
interpreter for. Two of them are samples whose behaviour is stated in the
challenge description; the third, `courier.vm`, is the one we want to run. The
solve is to work out the instruction set from the two samples, write a tiny
emulator, and let the courier program print the flag.

## The handout

```
$ file *
courier.vm: data
hello.vm:   data
math.vm:    data
$ strings -n 4 courier.vm
EVMC
```

Nothing readable apart from a four-byte `EVMC` magic, so the flag is not
sitting in the file. The description says the machine has eight registers and
tells us what the two samples do:

- `hello.vm` prints `HI`;
- `math.vm` ends with `r0=250 r1=11 r2=5 r3=14`.

Everything else about the format has to come from the bytes.

## Step 1 - Find the instruction size with hello.vm

```
$ xxd -g 1 hello.vm
00000000: 45 56 4d 43 17 00 48 00 8a 00 00 00 17 00 49 00  EVMC..H.......I.
00000010: 8a 00 00 00 ff 00 00 00                          ........
```

After the `EVMC` magic there are 20 bytes, and the pattern repeats every four.
Skipping the magic and printing four bytes per line makes it obvious:

```
$ xxd -s 4 -c 4 -g 1 hello.vm
00000004: 17 00 48 00  ..H.
00000008: 8a 00 00 00  ....
0000000c: 17 00 49 00  ..I.
00000010: 8a 00 00 00  ....
00000014: ff 00 00 00  ....
```

The program prints `HI`, and `0x48`/`0x49` are `H`/`I`, so:

- `17 a b _` loads the immediate `b` into register `a`;
- `8a a _ _` outputs register `a`;
- `ff` ends the program.

## Step 2 - Find the arithmetic with math.vm

```
$ xxd -s 4 -c 4 -g 1 math.vm
00000004: 17 00 fa 00  ....
00000008: 17 01 0b 00  ....
0000000c: 39 02 00 01  9...
00000010: 52 03 02 01  R...
00000014: ff 00 00 00  ....
```

The two loads set `r0 = 0xfa = 250` and `r1 = 0x0b = 11`, which matches the
stated final registers. The two new opcodes must produce `r2 = 5` and `r3 = 14`:

- `39 02 00 01` writes `r2` from `r0` and `r1`. `250 + 11 = 261`, and
  `261 mod 256 = 5`, so `0x39` is an addition that wraps to a byte. (XOR would
  give 241 and OR 251.)
- `52 03 02 01` writes `r3` from `r2` and `r1`. `5 ^ 11 = 14`, so `0x52` is XOR.
  (Addition would give 16.)

Both take the destination register first, followed by the two source registers.

| Opcode | Bytes         | Meaning                              |
| ------ | ------------- | ------------------------------------ |
| `0x17` | `17 a b 00`   | `reg[a] = b`                         |
| `0x39` | `39 a b c`    | `reg[a] = (reg[b] + reg[c]) mod 256` |
| `0x52` | `52 a b c`    | `reg[a] = reg[b] ^ reg[c]`           |
| `0x8a` | `8a a 00 00`  | output `reg[a]`                      |
| `0xff` | `ff 00 00 00` | halt                                 |

## Step 3 - Read courier.vm

`courier.vm` uses exactly these five opcodes and nothing else:

```
$ xxd -s 4 -c 4 -p courier.vm | cut -c1-2 | sort | uniq -c
     98 17
     32 39
     33 52
     32 8a
      1 ff
```

Its first instructions show the pattern used for every character:

```
$ xxd -s 4 -c 4 -g 1 courier.vm | head -12
00000004: 17 00 ed 00  ....
00000008: 17 01 d7 00  ....
0000000c: 39 02 00 01  9...
00000010: 17 03 87 00  ....
00000014: 52 02 03 02  R...
00000018: 8a 02 00 00  ....
0000001c: 17 05 aa 00  ....
00000020: 17 06 a0 00  ....
00000024: 39 05 05 06  9...
00000028: 17 00 13 00  ....
0000002c: 52 01 05 00  R...
00000030: 8a 01 00 00  ....
```

Doing the first group by hand: `r0 = 0xed`, `r1 = 0xd7`,
`r2 = (0xed + 0xd7) mod 256 = 0xc4`, `r3 = 0x87`, `r2 = 0x87 ^ 0xc4 = 0x43`, then
output `r2`, which is `C`. The second group gives
`(0xaa + 0xa0) mod 256 = 0x4a`, `0x4a ^ 0x13 = 0x59`, which is `Y`. That is the
start of the flag format, so the opcode table is right.

Three things make this awkward to shortcut:

- none of the loaded immediates is printable, which is why `strings` shows
  nothing;
- every output goes through both the wrapping add and the XOR, so both opcodes
  have to be understood correctly;
- the registers used rotate from one character to the next, and the destination
  sometimes overlaps a source (`39 05 05 06`), so the register state has to be
  tracked rather than pattern-matched.

The file also ends with one extra calculation that is never printed:

```
$ xxd -s 4 -c 4 -g 1 courier.vm | tail -5
00000300: 8a 07 00 00  ....
00000304: 17 06 a1 00  ....
00000308: 17 07 e2 00  ....
0000030c: 52 07 06 07  R...
00000310: ff 00 00 00  ....
```

`0xa1 ^ 0xe2 = 0x43` (`C`) is left in `r7`, but there is no `8a` after it. That
is why there are 33 XORs and only 32 outputs: collecting "one character per XOR"
without emulating gives one character too many.

## Step 4 - Emulate it

A loop over the four-byte instructions with a list of eight registers is all it
takes:

```python
from pathlib import Path
import sys

data = Path(sys.argv[1]).read_bytes()
reg = [0] * 8
out = bytearray()
for pc in range(4, len(data), 4):
    op, a, b, c = data[pc : pc + 4]
    if op == 0x17:
        reg[a] = b
    elif op == 0x39:
        reg[a] = (reg[b] + reg[c]) & 0xFF
    elif op == 0x52:
        reg[a] = reg[b] ^ reg[c]
    elif op == 0x8A:
        out.append(reg[a])
    elif op == 0xFF:
        break
print(out.decode())
```

Checking it against the two samples first confirms the emulator before trusting
it on the courier. `sol/solve.py` is the same loop with a `--registers` switch:

```
$ python sol/solve.py distrib/hello.vm
HI
$ python sol/solve.py --registers distrib/math.vm

r0=250 r1=11 r2=5 r3=14 r4=0 r5=0 r6=0 r7=0
$ python sol/solve.py distrib/courier.vm
CYBLTZ2026{31gh7_r3G5_0n3_v01c3}
```

## Flag

```
CYBLTZ2026{31gh7_r3G5_0n3_v01c3}
```

## Solve script

`solve.py` is standalone and standard-library only. From the challenge
directory:

```sh
$ python sol/solve.py
CYBLTZ2026{31gh7_r3G5_0n3_v01c3}
```

It takes an optional image path (default `distrib/courier.vm`) and rejects any
opcode outside the five recovered above.
