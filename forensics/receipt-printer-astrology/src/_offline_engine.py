"""Generate and validate the Receipt Printer Astrology handout.

The flag is rasterized through the RP-5x7 printer font, framed into 8E1 UART
bit periods (one CSV sample per bit), and written as a logic capture. A single
bad-parity service-glitch frame is inserted immediately after the four magic
bytes so that a decoder which ignores parity drifts the raster header.
"""

from __future__ import annotations

import struct
from pathlib import Path

FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "_": ["00000", "00000", "00000", "00000", "00000", "00000", "11111"],
    "{": ["00110", "00100", "00100", "11000", "00100", "00100", "00110"],
    "}": ["01100", "00100", "00100", "00011", "00100", "00100", "01100"],
    "e": ["00000", "01110", "10001", "11111", "10000", "01110", "00000"],
    "x": ["00000", "10001", "01010", "00100", "01010", "10001", "00000"],
    "a": ["00000", "01110", "00001", "01111", "10001", "01111", "00000"],
    "m": ["00000", "11011", "10101", "10101", "10101", "10101", "00000"],
    "p": ["00000", "11110", "10001", "11110", "10000", "10000", "00000"],
    "n": ["00000", "11110", "10001", "10001", "10001", "10001", "00000"],
    "o": ["00000", "01110", "10001", "10001", "10001", "01110", "00000"],
    "r": ["00000", "10110", "11001", "10000", "10000", "10000", "00000"],
    "y": ["00000", "10001", "10001", "01111", "00001", "11110", "00000"],
    "l": ["01100", "00100", "00100", "00100", "00100", "01110", "00000"],
    "f": ["00110", "01001", "01000", "11100", "01000", "01000", "00000"],
    "g": ["00000", "01111", "10001", "01111", "00001", "11110", "00000"],
}

UART_INITIAL_IDLE_BITS = 8
UART_FRAME_BITS = 11
UART_INTERFRAME_IDLE_BITS = 1
UART_FRAME_STRIDE = UART_FRAME_BITS + UART_INTERFRAME_IDLE_BITS
GLYPH_WIDTH = 5
GLYPH_STRIDE = 6


def _font_table_text() -> str:
    lines = [
        "# RP-5x7 printer font",
        "# Columns: Unicode code point, character, seven top-to-bottom rows.",
        "# Within each row, 1 is a printed dot and 0 is blank.",
    ]
    for char in sorted(FONT_5X7, key=ord):
        lines.append(f"U+{ord(char):04X}\t{char}\t{'/'.join(FONT_5X7[char])}")
    return "\n".join(lines) + "\n"


def _load_font_table(path: Path) -> dict[str, list[str]]:
    font: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        codepoint, char, encoded_rows = line.split("\t")
        rows = encoded_rows.split("/")
        if codepoint != f"U+{ord(char):04X}":
            raise ValueError(f"font code point mismatch for {char!r}")
        if len(rows) != 7 or any(
            len(row) != GLYPH_WIDTH or set(row) - {"0", "1"} for row in rows
        ):
            raise ValueError(f"invalid RP-5x7 glyph for {char!r}")
        font[char] = rows
    if not font:
        raise ValueError("RP-5x7 font table is empty")
    return font


def _render_text(text: str) -> tuple[int, int, bytes]:
    rows = ["" for _ in range(7)]
    for char in text:
        glyph = FONT_5X7[char]
        for row in range(7):
            rows[row] += glyph[row] + "0"
    width = len(rows[0])
    bits = "".join(rows)
    payload = bytearray()
    for offset in range(0, len(bits), 8):
        payload.append(int(bits[offset : offset + 8].ljust(8, "0"), 2))
    return width, 7, bytes(payload)


def generate_receipt(dist: Path, flag: str) -> None:
    if any(char not in FONT_5X7 for char in flag):
        raise ValueError("receipt flag uses an unsupported glyph")
    width, height, raster = _render_text(flag)
    stream = b"RAST" + struct.pack("<HH", width, height) + raster
    levels = [1] * UART_INITIAL_IDLE_BITS
    for byte_index, value in enumerate(stream):
        if byte_index == 4:
            # A captured zero byte with deliberately bad even parity is a
            # framing near miss, not part of the RAST payload.
            levels.extend([0, *([0] * 8), 1, 1, 1])
        data_bits = [(value >> bit) & 1 for bit in range(8)]
        parity = sum(data_bits) & 1
        levels.extend([0, *data_bits, parity, 1, *([1] * UART_INTERFRAME_IDLE_BITS)])
    with (dist / "uart_capture.txt").open("w", encoding="utf-8") as handle:
        handle.write("sample,level\n")
        for index, level in enumerate(levels):
            handle.write(f"{index},{level}\n")
    (dist / "font_table.txt").write_text(_font_table_text(), encoding="utf-8")
    validate_receipt_artifacts(dist)


def _decode_uart(path: Path) -> bytes:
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


def validate_receipt_artifacts(dist: Path) -> str:
    lines = (dist / "uart_capture.txt").read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "sample,level":
        raise ValueError("UART capture header is invalid")
    levels = [int(line.split(",")[1]) for line in lines[1:]]
    if set(levels) - {0, 1}:
        raise ValueError("UART capture contains a non-binary logic level")
    if levels[:UART_INITIAL_IDLE_BITS] != [1] * UART_INITIAL_IDLE_BITS:
        raise ValueError("UART capture must begin with eight idle-high samples")
    framed = levels[UART_INITIAL_IDLE_BITS:]
    if len(framed) % UART_FRAME_STRIDE:
        raise ValueError("UART capture does not contain complete 12-sample records")
    bad_parity_offsets = []
    for offset in range(UART_INITIAL_IDLE_BITS, len(levels), UART_FRAME_STRIDE):
        frame = levels[offset : offset + UART_FRAME_STRIDE]
        data = frame[1:9]
        if frame[0] != 0 or frame[10] != 1 or frame[11] != 1:
            raise ValueError(
                f"invalid start, stop, or inter-frame idle bit at sample {offset}"
            )
        if (sum(data) + frame[9]) & 1:
            bad_parity_offsets.append(offset)
            if frame != [0, *([0] * 8), 1, 1, 1]:
                raise ValueError(f"unexpected bad-parity frame at sample {offset}")
    if bad_parity_offsets != [UART_INITIAL_IDLE_BITS + 4 * UART_FRAME_STRIDE]:
        raise ValueError("expected one service-glitch frame immediately after RAST")

    stream = _decode_uart(dist / "uart_capture.txt")
    if len(stream) != len(framed) // UART_FRAME_STRIDE - 1:
        raise ValueError("falling-edge decoder did not exclude the bad-parity frame")
    if stream[:4] != b"RAST":
        raise ValueError("raster header missing")
    width, height = struct.unpack_from("<HH", stream, 4)
    raster = stream[8:]
    pixel_count = width * height
    expected_bytes = (pixel_count + 7) // 8
    if len(raster) != expected_bytes:
        raise ValueError(
            f"raster payload is {len(raster)} bytes; expected {expected_bytes}"
        )
    packed_bits = "".join(f"{byte:08b}" for byte in raster)
    if any(bit != "0" for bit in packed_bits[pixel_count:]):
        raise ValueError("unused trailing raster bits must be zero")
    bits = packed_bits[:pixel_count]
    rows = [bits[row * width : (row + 1) * width] for row in range(height)]
    if height != 7 or width % GLYPH_STRIDE:
        raise ValueError("raster must contain 7-row, 6-column glyph cells")
    for separator in range(GLYPH_WIDTH, width, GLYPH_STRIDE):
        if any(row[separator] != "0" for row in rows):
            raise ValueError(f"separator column {separator} is not blank")

    font = _load_font_table(dist / "font_table.txt")
    if font != {char: FONT_5X7[char] for char in sorted(FONT_5X7, key=ord)}:
        raise ValueError("distributed RP-5x7 table does not match the generator font")
    inverse = {tuple(value): key for key, value in font.items()}
    if len(inverse) != len(font):
        raise ValueError("RP-5x7 table contains duplicate glyphs")
    text = []
    for start in range(0, width, GLYPH_STRIDE):
        glyph = tuple(row[start : start + GLYPH_WIDTH] for row in rows)
        if glyph not in inverse:
            raise ValueError(f"unknown RP-5x7 glyph at column {start}")
        text.append(inverse[glyph])
    result = "".join(text)
    if not result.startswith("CYBLTZ2026{") or not result.endswith("}"):
        raise ValueError("decoded receipt does not have the required flag wrapper")
    return result


def solve_receipt(dist: Path) -> str:
    return validate_receipt_artifacts(dist)
