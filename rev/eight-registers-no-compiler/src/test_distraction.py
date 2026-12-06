"""The handout regenerates exactly, and only a full EVMC emulation wins."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import generate_vm

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)

HANDOUT = ("courier.vm", "hello.vm", "math.vm")


def instructions(name: str) -> list[tuple[int, ...]]:
    data = (DIST / name).read_bytes()
    return [tuple(data[pc : pc + 4]) for pc in range(4, len(data), 4)]


def emulate(name: str, add=lambda x, y: (x + y) & 0xFF, xor=lambda x, y: x ^ y):
    # Same machine as sol/solve.py, with swappable arithmetic so the tests can
    # model a player who misreads one of the two arithmetic opcodes.
    reg = [0] * 8
    out = []
    for op, a, b, c in instructions(name):
        if op == solve.MOVI:
            reg[a] = b
        elif op == solve.ADD:
            reg[a] = add(reg[b], reg[c])
        elif op == solve.XOR:
            reg[a] = xor(reg[b], reg[c])
        elif op == solve.OUT:
            out.append(reg[a])
        elif op == solve.HALT:
            break
    return out


class EightRegistersTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_vm(Path(tmp), FLAG)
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

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_samples_behave_as_described(self):
        # The description promises these two behaviours; they are what lets a
        # player identify every opcode.
        output, _ = solve.run(DIST / "hello.vm")
        self.assertEqual(output, b"HI")
        output, registers = solve.run(DIST / "math.vm")
        self.assertEqual(output, b"")
        self.assertEqual(registers[:4], [250, 11, 5, 14])
        self.assertEqual(registers[4:], [0, 0, 0, 0])

    def test_flag_is_not_stored_in_cleartext(self):
        for name in HANDOUT:
            self.assertNotIn(b"CYBLTZ2026", (DIST / name).read_bytes(), name)

    def test_immediates_are_never_printable(self):
        # Collecting MOVI operands (or running strings) yields nothing readable.
        immediates = [b for op, _a, b, _c in instructions("courier.vm") if op == 0x17]
        self.assertEqual(len(immediates), 3 * len(FLAG) + 2)
        self.assertFalse([value for value in immediates if 0x20 <= value < 0x7F])

    def test_every_output_needs_both_arithmetic_opcodes(self):
        flag = list(FLAG.encode())
        self.assertEqual(emulate("courier.vm"), flag)
        # Misreading either arithmetic opcode garbles most of the output: only
        # stray bytes survive, never the flag.
        for attempt in (
            emulate("courier.vm", add=lambda x, y: x ^ y),
            emulate("courier.vm", xor=lambda x, y: (x + y) & 0xFF),
        ):
            self.assertEqual(len(attempt), len(flag))
            correct = sum(got == want for got, want in zip(attempt, flag))
            self.assertLess(correct, len(flag) // 2)
        # Both ADD operands always have the top bit set, so every sum overflows
        # and an emulator that forgets the byte wrap is off on every output.
        unwrapped = emulate("courier.vm", add=lambda x, y: x + y)
        self.assertTrue(all(value > 0xFF for value in unwrapped))

    def test_trailing_xor_is_never_emitted(self):
        # The final XOR computes one more printable byte but no OUT follows, so
        # a static "one byte per XOR" scan yields a longer string than the flag.
        ops = [op for op, *_ in instructions("courier.vm")]
        self.assertEqual(ops.count(solve.XOR), len(FLAG) + 1)
        self.assertEqual(ops.count(solve.OUT), len(FLAG))
        self.assertEqual(ops[-2:], [solve.XOR, solve.HALT])


if __name__ == "__main__":
    unittest.main()
