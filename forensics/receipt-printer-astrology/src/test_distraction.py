"""The handout regenerates exactly, and only a parity-aware UART decode wins."""

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import generate_receipt, solve_receipt

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)

HANDOUT = ("font_table.txt", "uart_capture.txt")


def capture_levels() -> list[int]:
    lines = (DIST / "uart_capture.txt").read_text(encoding="utf-8").splitlines()
    return [int(line.split(",")[1]) for line in lines[1:]]


def fixed_stride_bytes(levels: list[int]) -> bytes:
    # Accepts every start bit on a fixed 12-sample stride without validating
    # parity, so the service-glitch frame is read as a spurious 0x00 byte.
    output = bytearray()
    index = 8
    while index + 10 < len(levels):
        if levels[index] != 0:
            index += 1
            continue
        data = levels[index + 1 : index + 9]
        output.append(sum(bit << pos for pos, bit in enumerate(data)))
        index += 12
    return bytes(output)


def msb_first_bytes(levels: list[int]) -> bytes:
    # Parity-aware framing but reconstructs each byte MSB-first instead of
    # LSB-first.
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
        output.append(sum(bit << (7 - pos) for pos, bit in enumerate(data)))
        index += 12
    return bytes(output)


class ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = capture_levels()

    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_receipt(Path(tmp), FLAG)
            self.assertEqual(
                sorted(path.name for path in Path(tmp).iterdir()), list(HANDOUT)
            )
            for name in HANDOUT:
                self.assertEqual(
                    (Path(tmp) / name).read_bytes(),
                    (DIST / name).read_bytes(),
                    f"{name} is not byte-identical",
                )

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)
        self.assertEqual(solve_receipt(DIST), FLAG)

    def test_flag_is_not_stored_in_cleartext(self):
        self.assertNotIn(b"CYBLTZ2026", (DIST / "uart_capture.txt").read_bytes())

    def test_fixed_stride_decoder_corrupts_header(self):
        # The glitch byte shifts the RAST header, so width*height no longer
        # matches a 7-row glyph raster and the flag cannot be read.
        stream = fixed_stride_bytes(self.levels)
        self.assertEqual(stream[:4], b"RAST")
        _width, height = struct.unpack_from("<HH", stream, 4)
        # The parity-aware decode yields a 7-row raster; the naive one does not.
        self.assertNotEqual(height, 7)

    def test_msb_first_byte_order_breaks_magic(self):
        self.assertNotEqual(msb_first_bytes(self.levels)[:4], b"RAST")


if __name__ == "__main__":
    unittest.main()
