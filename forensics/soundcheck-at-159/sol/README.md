# Soundcheck at 1:59 Writeup

## Overview

We get `soundcheck.wav`. The audio is just a buzzing test tone, so there's nothing to hear. The message is in the WAV's metadata: ten cue labels holding Base64 fragments. The trick is putting them in the right order. The labels are stored shuffled, and only the sample offsets in the `cue ` chunk give the real playback order.

## The handout

The description only says the cue display shows the chorus before the intro, so something about the order is wrong. Start by identifying the file:

```sh
file soundcheck.wav
```

```text
soundcheck.wav: RIFF (little-endian) data, WAVE audio, Microsoft PCM, 8 bit, mono 8000 Hz
```

It's a normal, playable WAV. `strings` shows something more interesting than audio near the start of the file:

```sh
strings -n 4 soundcheck.wav | head -24
```

```text
RIFF
WAVEfmt 
LIST
adtllabl
FRaMj
labl	
N2gz
labl	
cnU1
labl	
NExf
labl	
Y2gw
labl
Q1lCT
labl	
fQ==
labl
jdTNf
labl
AyNnt
labl	
X3Iz
cue 
```

Ten short Base64-looking strings, each after a `labl` tag. `Q1lC` decodes to `CYB`, and `fQ==` decodes to `}`, so these are pieces of the flag. Joining them in the order they're stored doesn't work (traceback trimmed to its last line):

```sh
python3 -c "import base64; print(base64.b64decode('FRaMjN2gzcnU1NExfY2gwQ1lCTfQ==jdTNfAyNntX3Iz'))"
```

```text
binascii.Error: Incorrect padding
```

So we need to understand where these strings live and what orders them.

## Walking the RIFF chunks

A WAV file is a RIFF container. After the 12-byte header (`RIFF`, a little-endian size, `WAVE`), it's a list of chunks: a 4-byte ID, a 4-byte little-endian body size, then the body. If the size is odd, one pad byte follows, so the next chunk starts at `offset + 8 + size + (size & 1)`. A small script lists the top-level chunks:

```python
import struct, sys

blob = open(sys.argv[1], "rb").read()
off = 12
while off < len(blob):
    kind, size = blob[off : off + 4], struct.unpack_from("<I", blob, off + 4)[0]
    print(
        f"{off:#08x} {kind} size={size} {blob[off + 8 : off + 12] if kind == b'LIST' else ''}"
    )
    off += 8 + size + (size & 1)
```

```text
0x00000c b'fmt ' size=16 
0x000024 b'LIST' size=184 b'adtl'
0x0000e4 b'cue ' size=244 
0x0001e0 b'data' size=952000 
0x0e88a8 b'LIST' size=92 b'INFO'
```

Besides the usual `fmt ` and `data` (952000 samples at 8000 Hz = 1:59), there are three metadata chunks:

- `LIST/adtl`, "associated data list", holds `labl` records: a text label attached to a cue point.
- `cue ` (with a trailing space) holds the cue points themselves: positions in the audio.
- `LIST/INFO` holds ordinary tags such as title and comment.

## The labels

Here's the `LIST/adtl` chunk in a hex dump:

```sh
xxd -l 0xf0 soundcheck.wav
```

```text
00000000: 5249 4646 0489 0e00 5741 5645 666d 7420  RIFF....WAVEfmt 
00000010: 1000 0000 0100 0100 401f 0000 401f 0000  ........@...@...
00000020: 0100 0800 4c49 5354 b800 0000 6164 746c  ....LIST....adtl
00000030: 6c61 626c 0a00 0000 6100 0000 4652 614d  labl....a...FRaM
00000040: 6a00 6c61 626c 0900 0000 1d00 0000 4e32  j.labl........N2
00000050: 677a 0000 6c61 626c 0900 0000 3d00 0000  gz..labl....=...
00000060: 636e 5531 0000 6c61 626c 0900 0000 2900  cnU1..labl....).
00000070: 0000 4e45 7866 0000 6c61 626c 0900 0000  ..NExf..labl....
00000080: 0700 0000 5932 6777 0000 6c61 626c 0a00  ....Y2gw..labl..
00000090: 0000 3500 0000 5131 6c43 5400 6c61 626c  ..5...Q1lCT.labl
000000a0: 0900 0000 1300 0000 6651 3d3d 0000 6c61  ........fQ==..la
000000b0: 626c 0a00 0000 4700 0000 6a64 544e 6600  bl....G...jdTNf.
000000c0: 6c61 626c 0a00 0000 0b00 0000 4179 4e6e  labl........AyNn
000000d0: 7400 6c61 626c 0900 0000 5900 0000 5833  t.labl....Y...X3
000000e0: 497a 0000 6375 6520 f400 0000 0a00 0000  Iz..cue ........
```

Each `labl` subchunk is a size, a 4-byte cue ID, then NUL-terminated text. The first one at `0x30` has size `0x0a` (10), cue ID `0x61` (97) and text `FRaMj`. The second, at `0x42`, has size 9, which is odd, so a pad byte follows before the next `labl` at `0x54`. That's why some labels end in `00 00`.

`exiftool` decodes these for us. Use `-a` so it shows every label instead of just the first:

```sh
exiftool -a -s -CuePointLabel soundcheck.wav
```

```text
CuePointLabel                   : 97 FRaMj
CuePointLabel                   : 29 N2gz
CuePointLabel                   : 61 cnU1
CuePointLabel                   : 41 NExf
CuePointLabel                   : 7 Y2gw
CuePointLabel                   : 53 Q1lCT
CuePointLabel                   : 19 fQ==
CuePointLabel                   : 71 jdTNf
CuePointLabel                   : 11 AyNnt
CuePointLabel                   : 89 X3Iz
```

Now every fragment has a cue ID, but the IDs aren't in any useful order.

## The cue points

The `cue ` chunk at `0xe4` starts with a count (`0a 00 00 00`, so 10 points) at `0xec`. The 24-byte records start at `0xf0`, so dumping 24 bytes per line puts one record on each line:

```sh
xxd -s 0xf0 -l 240 -c 24 soundcheck.wav
```

```text
000000f0: 2900 0000 0000 0000 6461 7461 0000 0000 0000 0000 c0aa 0800  ).......data............
00000108: 1300 0000 0000 0000 6461 7461 0000 0000 0000 0000 00b2 0c00  ........data............
00000120: 4700 0000 0000 0000 6461 7461 0000 0000 0000 0000 80a3 0400  G.......data............
00000138: 3500 0000 0000 0000 6461 7461 0000 0000 0000 0000 409c 0000  5.......data........@...
00000150: 5900 0000 0000 0000 6461 7461 0000 0000 0000 0000 0053 0700  Y.......data.........S..
00000168: 0700 0000 0000 0000 6461 7461 0000 0000 0000 0000 8002 0a00  ........data............
00000180: 3d00 0000 0000 0000 6461 7461 0000 0000 0000 0000 405a 0b00  =.......data........@Z..
00000198: 0b00 0000 0000 0000 6461 7461 0000 0000 0000 0000 c04b 0300  ........data.........K..
000001b0: 6100 0000 0000 0000 6461 7461 0000 0000 0000 0000 00f4 0100  a.......data............
000001c8: 1d00 0000 0000 0000 6461 7461 0000 0000 0000 0000 40fb 0500  ........data........@...
```

Each record is six little-endian fields:

| Offset | Field            | Here             |
| ------ | ---------------- | ---------------- |
| `0x00` | `dwIdentifier`   | the cue ID       |
| `0x04` | `dwPosition`     | always 0         |
| `0x08` | `fccChunk`       | `data`           |
| `0x0c` | `dwChunkStart`   | 0                |
| `0x10` | `dwBlockStart`   | 0                |
| `0x14` | `dwSampleOffset` | where the cue is |

The first record is cue ID `0x29` = 41 with sample offset `0x0008aac0` = 568000, which is 71 seconds in. `dwPosition` is zero everywhere, so the last field is the one that matters. Reading all ten with Python and sorting by offset:

```python
import struct

blob = open("soundcheck.wav", "rb").read()
count = struct.unpack_from("<I", blob, 0xEC)[0]
for i in range(count):
    cue_id, *_, sample = struct.unpack_from("<II4sIII", blob, 0xF0 + 24 * i)
    print(cue_id, sample, sample / 8000)
```

```sh
python3 cues.py | sort -n -k2
```

```text
53 40000 5.0
97 128000 16.0
11 216000 27.0
71 304000 38.0
29 392000 49.0
89 480000 60.0
41 568000 71.0
7 656000 82.0
61 744000 93.0
19 832000 104.0
```

That's the playback order: one cue every 11 seconds, starting at 0:05.

## A red herring at the end

The `LIST/INFO` chunk at the end of the file has a comment that looks like an answer:

```sh
xxd -s 0xe88a8 soundcheck.wav
```

```text
000e88a8: 4c49 5354 5c00 0000 494e 464f 494e 414d  LIST\...INFOINAM
000e88b8: 1200 0000 313a 3539 2073 6372 6174 6368  ....1:59 scratch
000e88c8: 2074 616b 6500 4943 4d54 3500 0000 5265   take.ICMT5...Re
000e88d8: 6865 6172 7361 6c20 6c65 6467 6572 206f  hearsal ledger o
000e88e8: 7264 6572 3a20 372c 3131 2c31 392c 3239  rder: 7,11,19,29
000e88f8: 2c34 312c 3533 2c36 312c 3731 2c38 392c  ,41,53,61,71,89,
000e8908: 3937 0000                                97..
```

"Rehearsal ledger order: 7,11,19,…,97" is just the cue IDs sorted numerically. Following it gives `Y2gwAyNntfQ==N2gz…`, with the `fQ==` padding in the middle, which fails with the same `Incorrect padding` error. Only the `cue ` sample offsets give a valid Base64 string.

## Joining and decoding

Matching each cue ID in playback order to its label:

| Cue ID | Sample offset | Label   |
| -----: | ------------: | ------- |
|     53 |         40000 | `Q1lCT` |
|     97 |        128000 | `FRaMj` |
|     11 |        216000 | `AyNnt` |
|     71 |        304000 | `jdTNf` |
|     29 |        392000 | `N2gz`  |
|     89 |        480000 | `X3Iz`  |
|     41 |        568000 | `NExf`  |
|      7 |        656000 | `Y2gw`  |
|     61 |        744000 | `cnU1`  |
|     19 |        832000 | `fQ==`  |

It starts with `Q1lCT` (the `CYB` prefix) and ends with `fQ==` (the closing brace), which is a good sign. Join the labels and decode once:

```sh
python3 -c "import base64; print(base64.b64decode('Q1lCTFRaMjAyNntjdTNfN2gzX3IzNExfY2gwcnU1fQ==').decode())"
```

```text
CYBLTZ2026{cu3_7h3_r34L_ch0ru5}
```

## Flag

```text
CYBLTZ2026{cu3_7h3_r34L_ch0ru5}
```

## Solve script

[`solve.py`](./solve.py) walks the RIFF chunks (including pad bytes), maps cue IDs to sample offsets and to `labl` text, joins the labels in offset order and decodes them. It only needs the Python standard library and takes the WAV path as an optional argument.

```sh
python solve.py path/to/soundcheck.wav
```
