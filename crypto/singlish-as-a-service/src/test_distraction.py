"""The handout regenerates exactly, and only skipping retired cards recovers the flag."""

import tempfile
import unittest
from pathlib import Path

from _offline_engine import generate_singlish, solve_singlish

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)


class CardTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_singlish(Path(tmp), FLAG)
            for name in ("midnight.sas", "phrase_cards.txt"):
                self.assertEqual(
                    (Path(tmp) / name).read_bytes(), (DIST / name).read_bytes(), name
                )

    def test_solver_recovers_flag(self):
        self.assertEqual(solve_singlish(DIST), FLAG)

    def test_ignoring_retired_label_gives_wrong_flag(self):
        lines = (DIST / "phrase_cards.txt").read_text(encoding="utf-8").splitlines()
        pairs = []
        for plain_line, code_line in zip(lines[::2], lines[1::2]):
            plain = plain_line.split("PLAIN:", 1)[1].strip().split("|")
            code = code_line.split("CODE:", 1)[1].strip().split("|")
            pairs.extend(zip(code, plain))
        tokens = (DIST / "midnight.sas").read_text(encoding="utf-8").strip().split("|")
        first_seen: dict[str, str] = {}
        for token, atom in pairs:
            first_seen.setdefault(token, atom)
        last_seen = dict(pairs)
        for book in (first_seen, last_seen):
            self.assertNotEqual("".join(book[token] for token in tokens), FLAG)


if __name__ == "__main__":
    unittest.main()
