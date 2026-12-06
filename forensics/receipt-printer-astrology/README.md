# Receipt Printer Astrology

A thermal receipt printer glitched during a blackout, but a logic analyzer kept recording its serial line. The capture is one CSV sample per UART bit period. Decode the 8E1 frames (rejecting a single bad-parity service glitch), parse the `RAST` raster header, unpack the one-bit pixels MSB-first, and read the 5x7 printer font to recover the flag it tried to print.

## Challenge Description

Category: Forensics

A receipt printer sent static during the blackout, but its serial capture survived. Recover the constellation it tried to print.

## Files

- `distrib/uart_capture.txt`: logic capture, one CSV sample per UART bit period
- `distrib/font_table.txt`: the exact RP-5x7 printer font

No live service is required. The capture and raster specification below is also
published in the CTFd challenge description.

### Capture and RAST specification

**UART sampling**

- Each CSV row represents exactly one UART bit period. No oversampling, baud-rate recovery, or center sampling is required.
- The capture begins with eight idle-high samples.
- Each frame uses 8E1: start=0, eight data bits LSB-first, even parity, and stop=1.
- Every 11-bit UART frame is followed by exactly one idle-high inter-frame sample. Start bits are therefore 12 samples apart.

**RAST format**

- Offset 0x00, 4 bytes: ASCII RAST.
- Offset 0x04, 2 bytes: width as u16 little-endian.
- Offset 0x06, 2 bytes: height as u16 little-endian.
- Offset 0x08 onward: packed one-bit raster.
- Raster bits are packed continuously in row-major order with no byte alignment or padding between rows.
- Use exactly width*height pixel bits. Ignore unused trailing bits in the final byte; the generator sets them to zero.
- Each character uses five columns followed by one blank separator column. The exact printer alphabet is supplied in font_table.txt.
- You may decode the 5x7 cells with font_table.txt or read the rendered receipt visually.

## Flag Configuration

The flag is baked into `distrib/uart_capture.txt`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{574r_pr1n73R_457r0l0gy}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- After UART decoding, confirm the first four bytes are `RAST`; if not, inspect parity failures and frame alignment.
- If glyphs look mirrored, separate LSB-first UART byte transmission from MSB-first raster pixels before rendering the 5x7 cells.

## Author

Anonymous
