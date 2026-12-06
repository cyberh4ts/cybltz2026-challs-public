# Receipt Printer Astrology Writeup

## Overview

The handout is a logic-analyzer capture of a thermal receipt printer's serial
line, plus the printer's font table. Each CSV row is one UART bit
period, so there is no baud-rate recovery to do. Decoding the 8E1 frames yields
a tiny `RAST` raster image; rendering it on the 5x7 printer font prints the
flag. The only trap is a single bad-parity "service glitch" frame that a decoder
must reject, or the raster header drifts by one byte.

## The handout

```
distrib/uart_capture.txt   logic capture, one sample per UART bit period
distrib/font_table.txt     the exact RP-5x7 printer font
```

The challenge description gives the framing: the line idles high,
each frame is `start=0`, eight data bits **LSB-first**, even parity, `stop=1`,
followed by one idle-high inter-frame sample — so frame starts are 12 samples
apart. It does _not_ tell you how the bytes are packed into pixels or that the
capture contains a deliberately corrupt frame; those are the two things to work
out.

```
$ head -13 distrib/uart_capture.txt
sample,level
0,1
1,1
...
7,1
8,0      <- first start bit (high-to-low)
9,0
10,1
11,0
```

## Step 1 — Decode the UART frames

Scan for a start bit at each high-to-low transition. Read the eight data bits
LSB-first, verify even parity, and require the stop bit to be 1. On a valid
frame, jump forward 12 samples; on a parity or stop failure, advance a single
sample and keep scanning. That single-sample recovery is what skips the glitch
frame instead of folding it into the stream.

The bad frame sits at sample 56 (`8 + 4*12`), immediately after the four magic
bytes: its eight data bits are all zero but the parity bit is 1, so even parity
fails. A decoder that blindly steps 12 samples and ignores parity reads it as an
extra `0x00` byte and shifts everything after `RAST` by one.

Decoding correctly gives 187 bytes starting with the magic:

```
first 8 bytes: 52 41 53 54 cc 00 07 00
               R  A  S  T  <--w--> <--h-->
```

## Step 2 — Parse the RAST header

Per the brief: bytes `0x00:0x04` are `RAST`, `0x04:0x06` are the width as u16
little-endian, `0x06:0x08` are the height, and the packed raster starts at
`0x08`.

```
width  = 0x00cc = 204
height = 0x0007 = 7
raster = 187 - 8 = 179 bytes = (204*7 + 7)//8   ✓
```

## Step 3 — Unpack the pixels

UART transmits each byte LSB-first, but the raster pixels _inside_ each
reconstructed byte are MSB-first. Expand the 179 bytes to bits, take
the first `204 * 7 = 1428`, and split row-major into seven rows of 204. The four
trailing pad bits are zero. Rendering `1` as `#` and `0` as `.` prints a
receipt; every sixth column is the blank separator between glyphs:

```
.####.#...#.####..#.....#####.#####..###...###...###....##.
#.....#...#.#...#.#.......#.......#.#...#.#..##.#...#..#...
#......#.#..#...#.#.......#......#......#.#.#.#.....#.#....
#.......#...####..#.......#.....#......#..#.#.#....#..####.
#.......#...#...#.#.......#....#......#...##..#...#...#...#
#.......#...#...#.#.......#...#......#....#...#..#....#...#
.####...#...####..#####...#...#####.#####..###..#####..###
   C    Y    B    L    T    Z    2    0    2    6   ...
```

(The window above is the first ~58 columns; the full 204-column receipt
continues with the rest of the flag.)

## Step 4 — Read the font

Each 5x7 cell (five columns, then a blank separator) is looked up in
`font_table.txt`, which maps every glyph to its seven rows. Matching all 34
cells and joining them gives the full receipt text — the flag. (You can also
just read it off the rendered receipt by eye.)

## Flag

```
CYBLTZ2026{574r_pr1n73R_457r0l0gy}
```

## Solve script

`solve.py` is standalone and standard-library only. From the challenge
directory:

```sh
$ python sol/solve.py
CYBLTZ2026{574r_pr1n73R_457r0l0gy}
```

It decodes the UART stream (rejecting the glitch frame), parses the RAST header,
unpacks the pixels MSB-first, and matches each 5x7 cell against the supplied
font table — no generator or stored answer involved.
