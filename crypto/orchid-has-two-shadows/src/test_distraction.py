"""The handout regenerates exactly, and only the uppercase ORCHID pair wins."""

import hashlib
import hmac
import json
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from itertools import combinations
from pathlib import Path

from _offline_engine import generate_orchid

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
RAIN = ROOT.parent / "rain-has-a-public-key" / "distrib"
KOPI = ROOT.parent / "same-kopi-different-cup" / "distrib"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)

HANDOUT = ("orchid_transcript.json",)
DOC = json.loads((DIST / "orchid_transcript.json").read_text(encoding="utf-8"))
P = DOC["modulus"]
KEY = solve.receipt_key(RAIN, KOPI)


def points_by(canonicalise) -> dict[str, list[tuple[int, int]]]:
    # Same unmasking as sol/solve.py with a swappable identity rule, to model a
    # player who canonicalises the names differently.
    groups = {}
    for row in DOC["registry"]:
        name = canonicalise(row["raw_identity"])
        digest = hmac.new(
            KEY, b"ORCHID-SHARE-V2\x00" + name.encode(), hashlib.sha256
        ).digest()
        mask = int.from_bytes(digest, "big") % P
        groups.setdefault(name, []).append((row["slot"], row["masked_share"] ^ mask))
    return groups


class OrchidTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_orchid(Path(tmp), FLAG, RAIN, KOPI)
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
        self.assertNotIn(b"CYBLTZ2026", (DIST / "orchid_transcript.json").read_bytes())

    def test_nfkc_gives_two_colliding_pairs(self):
        groups = solve.unmask(DOC, KEY)
        pairs = {
            name: [slot for slot, _ in points]
            for name, points in groups.items()
            if len(points) > 1
        }
        self.assertEqual(pairs, {"ORCHID": [2, 6], "orchid": [4, 8]})
        # NFC leaves the fullwidth names alone, so it finds no collision at all.
        nfc = {unicodedata.normalize("NFC", r["raw_identity"]) for r in DOC["registry"]}
        self.assertEqual(len(nfc), len(DOC["registry"]))

    def test_only_the_uppercase_pair_matches_the_commitment(self):
        groups = solve.unmask(DOC, KEY)
        upper = solve.secret_at_zero(*groups["ORCHID"], P)
        lower = solve.secret_at_zero(*groups["orchid"], P)
        self.assertTrue(solve.matches_commitment(DOC, upper))
        self.assertFalse(solve.matches_commitment(DOC, lower))
        self.assertEqual(solve.open_seal(DOC, upper).decode(), FLAG)
        self.assertNotIn(b"CYBLTZ", solve.open_seal(DOC, lower))

    def test_no_other_pair_of_rows_matches(self):
        # Interpolating any two rows, whoever they belong to, only works for
        # slots 2 and 6.
        points = [point for group in solve.unmask(DOC, KEY).values() for point in group]
        winners = [
            (first[0], second[0])
            for first, second in combinations(sorted(points), 2)
            if solve.matches_commitment(DOC, solve.secret_at_zero(first, second, P))
        ]
        self.assertEqual(winners, [(2, 6)])

    def test_casefolding_the_names_fails(self):
        # Folding case merges all four orchid rows under one mask; no pair of
        # them then lands on the committed secret.
        folded = points_by(lambda raw: unicodedata.normalize("NFKC", raw).casefold())
        self.assertEqual(len(folded["orchid"]), 4)
        for first, second in combinations(folded["orchid"], 2):
            self.assertFalse(
                solve.matches_commitment(DOC, solve.secret_at_zero(first, second, P))
            )

    def test_raw_names_fail(self):
        # Masking with the printed name instead of its normalised form gives a
        # wrong share for the fullwidth row.
        raw = points_by(lambda name: name)
        points = [raw["ＯＲＣＨＩＤ"][0], raw["ORCHID"][0]]
        self.assertFalse(
            solve.matches_commitment(DOC, solve.secret_at_zero(*points, P))
        )

    def test_part_two_key_is_required(self):
        # The same pair under any other key does not match the commitment.
        for wrong in (bytes(32), KEY[::-1], KEY.hex().encode()):
            groups = solve.unmask(DOC, wrong)
            secret = solve.secret_at_zero(*groups["ORCHID"], P)
            self.assertFalse(solve.matches_commitment(DOC, secret))


if __name__ == "__main__":
    unittest.main()
