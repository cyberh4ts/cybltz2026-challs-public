"""Recover Receipt Printer Astrology from the public handout.

Decode the 8E1 UART capture (rejecting the bad-parity service glitch), parse
the RAST raster header, unpack the pixels MSB-first, and match each 5x7 cell
against the supplied printer font. No generator or stored answer is used.
"""

import argparse
import struct
from pathlib import Path

DEFAULT_DIST = Path(__file__).resolve().parents[1] / "distrib"

UART_FRAME_STRIDE = 12
GLYPH_WIDTH = 5
GLYPH_STRIDE = 6


def load_font_table(path: Path) -> dict[str, list[str]]:
    font: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        _codepoint, char, encoded_rows = line.split("\t")
        font[char] = encoded_rows.split("/")
    if not font:
        raise ValueError("RP-5x7 font table is empty")
    return font


def decode_uart(path: Path) -> bytes:
    # One CSV sample per UART bit period. Find a start bit at each high-to-low
    # transition, read eight data bits LSB-first, and require even parity plus a
    # stop bit. A parity/stop failure (the service glitch) advances one sample
    # and rescans, so the bad frame never enters the byte stream.
    levels = [int(line.split(",")[1]) for line in path.read_text().splitlines()[1:]]
    output = bytearray()
    index = 1
    while index + 10 < len(levels):
        if levels[index - 1] != 1 or levels[index] != 0:
            index += 1
            continue
        data = levels[index + 1 : index + 9]
        parity = levels[index + 9]
        stop = levels[index + 10]
        if stop != 1 or ((sum(data) + parity) & 1):
            index += 1
            continue
        output.append(sum(bit << position for position, bit in enumerate(data)))
        index += UART_FRAME_STRIDE
    return bytes(output)


def solve_receipt(dist: Path) -> str:
    stream = decode_uart(dist / "uart_capture.txt")
    if stream[:4] != b"RAST":
        raise ValueError("raster header missing")
    width, height = struct.unpack_from("<HH", stream, 4)
    raster = stream[8:]
    pixel_count = width * height
    packed_bits = "".join(f"{byte:08b}" for byte in raster)
    bits = packed_bits[:pixel_count]
    rows = [bits[row * width : (row + 1) * width] for row in range(height)]

    font = load_font_table(dist / "font_table.txt")
    inverse = {tuple(value): key for key, value in font.items()}
    text = []
    for start in range(0, width, GLYPH_STRIDE):
        glyph = tuple(row[start : start + GLYPH_WIDTH] for row in rows)
        if glyph not in inverse:
            raise ValueError(f"unknown RP-5x7 glyph at column {start}")
        text.append(inverse[glyph])
    return "".join(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", nargs="?", type=Path, default=DEFAULT_DIST)
    args = parser.parse_args()
    print(solve_receipt(args.dist.resolve()))


if __name__ == "__main__":
    main()
