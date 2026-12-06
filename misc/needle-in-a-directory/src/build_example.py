"""
Builds a small, non-destructive example challenge.zip — no zip bomb, shallow maze, quick to crack and inspect.

Usage:
    python3 build_example.py --passwords distrib/passwords.txt --output distrib/challenge.zip
"""

import argparse

from build import build

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build a small example challenge for team preview."
    )
    parser.add_argument(
        "--passwords", required=True, help="Full path to the password wordlist file"
    )
    parser.add_argument(
        "--output", required=True, help="Full path to write the example challenge.zip"
    )
    args = parser.parse_args()

    build(
        passwords_path=args.passwords,
        output_path=args.output,
        work_dir="build_example/data",
        max_depth=1,
        files_per_dir=2,
        dirs_per_dir=1,
        include_bomb=False,
    )
