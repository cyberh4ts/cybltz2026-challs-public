"""The handout regenerates exactly, and the seal needs the key plus Part 1."""

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import generate_rain

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
KOPI = ROOT.parent / "same-kopi-different-cup" / "distrib"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)

HANDOUT = ("rain_reports.json",)
DOC = json.loads((DIST / "rain_reports.json").read_text())
REPORTS = DOC["reports"]


def matches_public_key(x: int) -> bool:
    return pow(DOC["g"], x, DOC["p"]) == DOC["public"]


class RainTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_rain(Path(tmp), FLAG, KOPI)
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

    def test_flag_is_not_stored_in_cleartext(self):
        data = (DIST / "rain_reports.json").read_bytes()
        self.assertNotIn(b"CYBLTZ2026", data)
        self.assertFalse(base64.b64decode(DOC["sealed"]).startswith(b"CYBLTZ"))

    def test_every_report_is_a_valid_signature(self):
        p, q, g, public = (DOC[name] for name in ("p", "q", "g", "public"))
        for report in REPORTS:
            e = solve.challenge(report, q)
            self.assertEqual(
                pow(g, report["s"], p),
                report["R"] * pow(public, e, p) % p,
                report["message"],
            )

    def test_the_two_reports_give_the_key(self):
        self.assertEqual(len(REPORTS), 2)
        self.assertEqual(
            sorted(REPORTS[0]), ["R", "message", "rainfall", "s"], "report fields"
        )
        first, second = REPORTS
        self.assertTrue(
            matches_public_key(solve.recover_private_key(DOC, first, second))
        )
        # Ignoring the fault (treating the nonces as equal) gives a wrong key.
        q = DOC["q"]
        e1, e2 = solve.challenge(first, q), solve.challenge(second, q)
        no_delta = (second["s"] - first["s"]) * pow(e2 - e1, -1, q) % q
        self.assertFalse(matches_public_key(no_delta))

    def test_subtraction_order_must_be_consistent(self):
        # Mixing "report 2 minus report 1" on one side with the reverse on the
        # other flips the sign of the nonce difference.
        first, second = REPORTS
        q = DOC["q"]
        delta = (second["rainfall"] - first["rainfall"]) * 65537
        e1, e2 = solve.challenge(first, q), solve.challenge(second, q)
        mixed = (first["s"] - second["s"] - delta) * pow(e2 - e1, -1, q) % q
        self.assertFalse(matches_public_key(mixed))

    def test_challenge_hash_must_use_exact_bytes(self):
        first, second = REPORTS
        q = DOC["q"]
        delta = (second["rainfall"] - first["rainfall"]) * 65537

        def recover(hash_report):
            e1, e2 = hash_report(first), hash_report(second)
            return (second["s"] - first["s"] - delta) * pow(e2 - e1, -1, q) % q

        def with_newline(report):
            blob = f"{report['message']}|{report['R']}\n".encode()
            return int.from_bytes(hashlib.sha256(blob).digest(), "big") % q

        def little_endian(report):
            blob = f"{report['message']}|{report['R']}".encode()
            return int.from_bytes(hashlib.sha256(blob).digest(), "little") % q

        self.assertFalse(matches_public_key(recover(with_newline)))
        self.assertFalse(matches_public_key(recover(little_endian)))

    def test_part_one_binding_is_required(self):
        x = solve.recover_private_key(DOC, *REPORTS)
        binding = solve.kopi_binding(KOPI)
        self.assertEqual(len(binding), 16)
        self.assertEqual(solve.open_seal(DOC, x, binding).decode(), FLAG)
        # The signing key alone, or the binding as hex text instead of raw
        # bytes, does not open the seal.
        for wrong in (b"", binding.hex().encode(), bytes(16)):
            self.assertNotIn(b"CYBLTZ", solve.open_seal(DOC, x, wrong))


if __name__ == "__main__":
    unittest.main()
