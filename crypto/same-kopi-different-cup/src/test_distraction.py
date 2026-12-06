"""The handout regenerates exactly, and only the aligned keystream opens midnight."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import generate_kopi

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)

HANDOUT = ("known_order.txt", "receipts.txt")


class SameKopiTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_kopi(Path(tmp), FLAG)
            self.assertEqual(
                sorted(path.name for path in Path(tmp).iterdir()), list(HANDOUT)
            )
            for name in HANDOUT:
                self.assertEqual(
                    (Path(tmp) / name).read_bytes(),
                    (DIST / name).read_bytes(),
                    f"{name} is not byte-identical",
                )

    def test_handout_matches_challenge_yml(self):
        listed = [
            line.strip()[len("- distrib/") :]
            for line in (ROOT / "challenge.yml").read_text().splitlines()
            if line.strip().startswith("- distrib/")
        ]
        self.assertEqual(sorted(listed), list(HANDOUT))
        self.assertEqual(sorted(path.name for path in DIST.iterdir()), list(HANDOUT))

    def test_handout_uses_lf_line_endings(self):
        for name in HANDOUT:
            self.assertNotIn(b"\r", (DIST / name).read_bytes(), name)

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_flag_is_not_stored_in_cleartext(self):
        for name in HANDOUT:
            data = (DIST / name).read_bytes()
            self.assertNotIn(b"CYBLTZ2026", data, name)
            self.assertNotIn(b"CYBLTZ2026".hex().encode(), data, name)

    def test_known_order_covers_the_midnight_receipt(self):
        # No guessing or key cycling is needed: the known order is longer than
        # the target, so the recovered keystream covers all of it.
        receipts = solve.read_receipts(DIST / "receipts.txt")
        keystream = solve.recover_keystream(DIST)
        self.assertEqual(len(receipts["midnight"]), len(FLAG))
        self.assertGreaterEqual(len(keystream), len(receipts["midnight"]))

    def test_other_receipts_are_ordinary_orders(self):
        # Picking the wrong line decrypts cleanly but to an order, not a flag.
        receipts = solve.read_receipts(DIST / "receipts.txt")
        self.assertEqual(list(receipts), ["known", "morning", "noon", "midnight"])
        for label in ("known", "morning", "noon"):
            plain = solve.decrypt(DIST, label)
            self.assertTrue(plain.startswith(b"ORDER|table="), label)
            self.assertNotIn(b"CYBLTZ", plain, label)
        self.assertEqual(solve.decrypt(DIST, "midnight").decode(), FLAG)

    def test_keeping_the_line_ending_only_adds_a_byte(self):
        # A player who XORs the whole file (newline included) has one byte too
        # many; the first 47 bytes are still right, so the flag is unaffected.
        known_file = (DIST / "known_order.txt").read_bytes()
        receipts = solve.read_receipts(DIST / "receipts.txt")
        self.assertEqual(len(known_file), len(receipts["known"]) + 1)
        sloppy = solve.xor(known_file, receipts["known"])
        self.assertEqual(solve.xor(receipts["midnight"], sloppy).decode(), FLAG)

    def test_continuing_the_keystream_fails(self):
        # Treating the receipts as one continuous stream (midnight starting
        # where another receipt ended) gives nothing readable. The keystream is
        # a 32-byte key repeated, so only a whole period lines up again.
        receipts = solve.read_receipts(DIST / "receipts.txt")
        keystream = solve.recover_keystream(DIST)
        self.assertEqual(keystream[32:], keystream[: len(keystream) - 32])
        midnight = receipts["midnight"]
        for offset in range(1, len(keystream) - 11):
            shifted = solve.xor(midnight, keystream[offset:])
            self.assertEqual(shifted.startswith(b"CYBLTZ2026{"), offset == 32, offset)

    def test_xoring_hex_text_fails(self):
        # XORing the hex spelling instead of the decoded bytes yields no flag.
        line = (DIST / "receipts.txt").read_text().splitlines()[-1]
        known = (DIST / "known_order.txt").read_bytes().rstrip(b"\r\n")
        self.assertNotIn(b"CYBLTZ", solve.xor(line.split("=", 1)[1].encode(), known))


if __name__ == "__main__":
    unittest.main()
