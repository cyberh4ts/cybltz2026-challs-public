# The Lift Only Goes Sideways Writeup

## Overview

The handout is a lift controller's firmware image, a CAN bus log and a
"maintenance output card" that maps opaque label bytes to characters. The
firmware image is a per-frame handler, not a program that reads the supplied
log. Its current state is a zero-initialized persistent byte. Reversing the
table decoder and single-frame handler lets you reproduce repeated handler
calls over the log, carrying the returned state forward after each accepted
frame. The replay emits labels, and the card turns those labels into the flag.

## The handout

```
distrib/controller_firmware.bin   controller image
distrib/lift_can.log              CAN trace
distrib/maintenance_card.txt      label -> character card
```

The card is a shuffled `label=char` list with a header naming the table it
belongs to:

```
$ head -4 distrib/maintenance_card.txt
maintenance output card
# Controller table: LIFTST8 / CRC32=71c52b35
# Opaque label = display character; line order has no meaning
a2=U
```

The CAN log has a hex arbitration ID and an 8-byte payload per line. Most
frames are on `0x321`, with a few other IDs mixed in:

```
$ head -6 distrib/lift_can.log
timestamp can_id_hex data
0000.000 321 0200000000000000
0000.007 321 8000000000000000
0000.032 18f 3d00000000000000
0000.038 321 0800000000000000
0000.063 321 0100000000000000
$ awk 'NR>1{print $2}' distrib/lift_can.log | sort | uniq -c
      3 18f
      4 301
     51 321
      6 322
      4 5a0
```

The `0x321` payloads are always a single set bit, like button masks. Without
the controller's transition table there's no way to know what they do, so on
to the firmware.

## Step 1: Look at the firmware

Despite the `.bin` extension it's a tiny Windows executable with a custom
`.lift` section:

```
$ file controller_firmware.bin
controller_firmware.bin: PE32+ executable for MS Windows 6.00 (console), x86-64, 4 sections
$ rz-bin -S controller_firmware.bin
     paddr  size       vaddr  vsize align perm name   type flags
0x00000400 0x200 0x140001000 0x1000   0x0 -r-x .text  CNT_CODE
0x00000600 0x200 0x140002000 0x1000   0x0 -r-- .rdata CNT_INITIALIZED_DATA
0x00000000   0x0 0x140003000 0x1000   0x0 -rw- .data  CNT_INITIALIZED_DATA
0x00000800 0x400 0x140004000 0x1000   0x0 -r-- .lift  CNT_INITIALIZED_DATA
```

`.lift` starts with the string `LIFTST8` (matching the card's header),
followed by bytes that don't look like anything yet:

```
$ rizin -qc 'px 32 @ 0x140004000' controller_firmware.bin
- offset -    0 1  2 3  4 5  6 7  8 9  A B  C D  E F  0123456789ABCDEF
0x140004000  4c49 4654 5354 3884 0035 e6a7 ee8a 4f25  LIFTST8..5....O%
0x140004010  07a3 86a1 14f2 b7a4 621f a5e5 5d10 e8a7  ........b...]...
```

Analysis (Cutter, or `rizin -c aaa`) finds just four functions:

```
0x140001000    7 70           fcn.140001000
0x140001050    6 189          fcn.140001050
0x140001110    9 95           fcn.140001110
0x140001170    5 137          entry0
```

## Step 2: The table decoder

`entry0` calls `fcn.140001050` with a 528-byte stack buffer. That function reads
the `.lift` data:

```
0x140001059  movzx eax, byte [data.140004007]  ; .lift+7
0x140001063  movzx edx, byte [data.140004008]  ; .lift+8
0x14000106d  shl   esi, 0x08
0x140001070  or    esi, eax                    ; count = u16le(.lift+7)
0x140001072  lea   edx, qword [rsi*4]          ; size  = count * 4
...
0x1400010a0  movzx r10d, byte [r8+r9*1+0x09]   ; .lift+9+i
0x1400010a6  xor   r10b, 0xa5                  ; ^ 0xA5
0x1400010aa  mov   byte [rcx+r8*1], r10b       ; -> decoded[i]
...
0x1400010bd  movzx r8d, byte [rdx+rax*1+0x09]  ; 4 bytes right after the table,
...                                            ; assembled little-endian
0x1400010f7  call  fcn.140001000               ; checksum(decoded, size)
0x1400010fc  cmp   eax, edi
```

`fcn.140001000` is a bitwise CRC32 (polynomial `0xedb88320`). So the layout is:

```
"LIFTST8" | u16 count | count*4 bytes XORed with 0xA5 | u32 CRC32 of the decoded table
```

Here `count` is `0x0084` = 132 records.

## Step 3: The CAN handler

The handler accepts the retained controller state, ID `0x321`, the frame and
the decoded table. The PE entry routine demonstrates one frame callback. Its
state byte lives in static storage and starts at zero; an accepted frame writes
`next_state` back to that byte so a later callback continues from it. The
challenge's separate log must be replayed by the analyst because the PE image
does not itself parse or loop over `lift_can.log`.

In the shipped build, the caller loads the state byte from `.data`, passes it
to the handler, then stores the returned `next_state` back to the same address
when the handler reports a match. In Cutter, follow the read and write around
the call:

```
0x140001197  movzx ecx, byte [rip + 0x1e6a]  ; current state at 0x140003008
0x1400011c3  mov   dx, 0x321                 ; controller arbitration ID
0x1400011c7  call  fcn.140001110              ; one frame transition
0x1400011ce  je    0x1400011e6                ; no match: keep current state
0x1400011d5  mov   byte [rip + 0x1e2d], al   ; next_state -> 0x140003008
```

The entry routine demonstrates one callback; it does not loop over the log.
That repeated replay is performed by the contestant's analysis script.

```
0x140001115  cmp   edx, 0x321                  ; only arbitration ID 0x321
0x14000111b  jnz   0x14000116e                 ; -> return 0
0x140001123  movzx edx, byte [r8]              ; mask = frame[0]
...
0x140001148  cmp   byte [r9+r10*4], cl         ; record[0] == state ?
0x14000114e  cmp   byte [r9+r10*4+0x02], dl    ; record[2] == mask ?
0x140001155  movzx ecx, byte [r9+r10*4+0x01]   ; *next_state = record[1]
0x14000115e  movzx ecx, byte [r9+r10*4+0x03]   ; *label      = record[3]
0x140001166  mov   eax, 0x01
```

Each record is `(old_state, new_state, button_mask, label)`. A frame on another
ID, or a mask with no record for the current state, returns 0 and leaves the
state unchanged. The start state is `0`; after a matching frame, the returned
new state becomes the current state for the next log row.

## Step 4: Decode the table and replay the log

```python
import struct, zlib

blob = open("controller_firmware.bin", "rb").read()
off = blob.index(b"LIFTST8")
count = struct.unpack_from("<H", blob, off + 7)[0]
start, end = off + 9, off + 9 + count * 4
table = bytes(b ^ 0xA5 for b in blob[start:end])
stored = struct.unpack_from("<I", blob, end)[0]
print(
    f"marker @ {off:#x}, count {count}, crc stored {stored:08x} computed {zlib.crc32(table):08x}"
)
fsm = {(o, m): (n, l) for o, n, m, l in struct.iter_unpack("<4B", table)}
print(len(fsm), "unique (state, mask) keys from", len({o for o, m in fsm}), "states")

state, labels = 0, []
for line in open("lift_can.log").read().splitlines()[1:]:
    _, can_id, data = line.split()
    if can_id != "321":
        continue
    hit = fsm.get((state, int(data[:2], 16)))
    if hit:
        state, label = hit
        labels.append(label)
print(len(labels), "transitions, final state", hex(state))
print(" ".join(f"{l:02x}" for l in labels))
```

```
marker @ 0x800, count 132, crc stored 71c52b35 computed 71c52b35
132 unique (state, mask) keys from 49 states
34 transitions, final state 0x5
d4 77 26 ce b0 dc 61 10 aa 0a af f2 9e 30 45 7f 3c 8c 4f a9 ef b6 85 ad 2a 02 1f 8d c0 19 9c 6c 2e ba
```

The CRC matches, and it is the `71c52b35` from the card's header.
Each state has two or three possible buttons, so the table alone doesn't give
the path; the log picks the branch at every step. 17 of the 51 button presses
have no transition from the state the lift is in at that moment and are
ignored.

The `0x322` frames turn out to be the controller reporting its state. They
make a good sanity check: the six reports (`2f 04 8f 0e 57 05`) match the
replayed state after transitions 6, 12, 18, 24, 30 and 34.

## Step 5: Translate the labels

Look up each emitted label on the card in replay order:

```python
def card(name):
    lines = open(name).read().splitlines()[1:]
    return {
        int(k, 16): v
        for k, v in (x.split("=", 1) for x in lines if not x.startswith("#"))
    }


print("".join(card("maintenance_card.txt")[l] for l in labels))
```

```
CYBLTZ2026{51d3w4yS_57473_m4ch1n3}
```

## Flag

```
CYBLTZ2026{51d3w4yS_57473_m4ch1n3}
```

## Solve script

[`solve.py`](./solve.py) does the same decode, replay and lookup, taking the
handout directory as an optional argument:

```
$ python3 sol/solve.py
CYBLTZ2026{51d3w4yS_57473_m4ch1n3}
```
