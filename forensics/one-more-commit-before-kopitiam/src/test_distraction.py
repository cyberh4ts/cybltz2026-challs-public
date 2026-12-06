"""The handout regenerates exactly, and the flag only lives in the unnamed commit."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import generate_git

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
BUNDLE = DIST / "kopitiam.bundle"
FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True)


class BundleTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_git(Path(tmp), FLAG)
            for name in ("build_receipt.txt", "kopitiam.bundle"):
                self.assertEqual(
                    (Path(tmp) / name).read_bytes(), (DIST / name).read_bytes(), name
                )

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_flag_not_visible_without_object_recovery(self):
        self.assertNotIn(b"CYBLTZ2026", BUNDLE.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "clone", "-q", str(BUNDLE), "repo")
            repo = Path(tmp) / "repo"
            self.assertNotIn("CYBLTZ2026", git(repo, "log", "--all", "-p"))
            self.assertEqual(git(repo, "branch", "-a").count("incident"), 0)

    def test_draft_note_is_not_the_flag(self):
        receipt = (DIST / "build_receipt.txt").read_text().split()[3]
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            git(repo, "bundle", "unbundle", str(BUNDLE.resolve()))
            draft = git(repo, "show", f"{receipt}^:incident_note.txt")
        self.assertIn("PENDING-SUPERVISOR-SEAL", draft)
        self.assertNotIn("CYBLTZ2026", draft)


if __name__ == "__main__":
    unittest.main()
