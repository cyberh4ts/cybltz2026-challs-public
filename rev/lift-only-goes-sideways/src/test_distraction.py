"""The handout regenerates exactly, and only replaying the decoded FSM wins."""

import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import generate

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)

TEXT_HANDOUT = ("lift_can.log", "maintenance_card.txt")


class LiftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fsm = solve.load_table(DIST / "controller_firmware.bin")
        cls.labels = solve.replay(DIST / "lift_can.log", cls.fsm)

    def test_generator_reproduces_handout(self):
        # The PE wrapper depends on the LLVM version, so capture the embedded
        # table blob instead of compiling and check the shipped image holds it.
        compiled = {}

        def capture(blob, destination):
            compiled["blob"] = blob
            destination.write_bytes(blob)

        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(generate, "compile_firmware", capture),
        ):
            generate.generate(Path(tmp), FLAG)
            for name in TEXT_HANDOUT:
                self.assertEqual(
                    (Path(tmp) / name).read_bytes(),
                    (DIST / name).read_bytes(),
                    f"{name} is not byte-identical",
                )
        firmware = (DIST / "controller_firmware.bin").read_bytes()
        self.assertEqual(firmware.count(compiled["blob"]), 1)

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_flag_is_not_stored_in_cleartext(self):
        for path in DIST.iterdir():
            self.assertNotIn(b"CYBLTZ2026", path.read_bytes(), path.name)

    def test_table_without_xor_fails_crc(self):
        blob = (DIST / "controller_firmware.bin").read_bytes()
        start = blob.index(b"LIFTST8") + 9
        raw = blob[start : start + len(self.fsm) * 4]
        stored = int.from_bytes(blob[start + len(raw) : start + len(raw) + 4], "little")
        self.assertNotEqual(zlib.crc32(raw), stored)

    def test_card_order_alone_does_not_spell_flag(self):
        card = solve.load_card(DIST / "maintenance_card.txt")
        self.assertNotIn(FLAG, "".join(card.values()))
        self.assertNotIn(FLAG, "".join(card[k] for k in sorted(card)))


if __name__ == "__main__":
    unittest.main()
