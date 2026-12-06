"""
Builds a throwaway challenge and solves it end-to-end, to confirm
build.py and solve.py still work together correctly.

Run from the repo root:
    python3 sol/test.py -v
"""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHALLENGE_ZIP = os.path.join(ROOT, "distrib", "challenge-test.zip")
OUT_DIR = os.path.join(ROOT, "distrib", "out-test")
PASSWORDS = os.path.join(ROOT, "src", "rockyou3000.txt")
REAL_FLAG = "CYBLTZ2026{z1p_b0mbs_R_SC4ry}"  # keep in sync with src/build.py's FLAG


def run(cmd):
    return subprocess.run(cmd, check=False, cwd=ROOT, capture_output=True, text=True)


class ChallengeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = run(
            [
                "python3",
                "src/build.py",
                "--passwords",
                "src/rockyou3000.txt",
                "--output",
                "distrib/challenge-test.zip",
                "--no-bomb",
            ]
        )
        cls.build_result = result

    @classmethod
    def tearDownClass(cls):
        if os.path.isdir(OUT_DIR):
            shutil.rmtree(OUT_DIR)
        if os.path.isfile(CHALLENGE_ZIP):
            os.remove(CHALLENGE_ZIP)

    def test_build_creates_challenge_zip(self):
        self.assertEqual(self.build_result.returncode, 0, self.build_result.stderr)
        self.assertTrue(os.path.isfile(CHALLENGE_ZIP))

    def test_solve_finds_the_real_flag(self):
        result = run(
            [
                "python3",
                "sol/solve.py",
                "--zip",
                "distrib/challenge-test.zip",
                "--passwords",
                "src/rockyou3000.txt",
                "--out",
                "distrib/out-test",
            ]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            REAL_FLAG,
            result.stdout,
            f"real flag not found in solve.py output:\n{result.stdout}",
        )


if __name__ == "__main__":
    unittest.main()
