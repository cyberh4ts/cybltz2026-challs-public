import argparse
import os
from pathlib import Path

from _offline_engine import generate_rain

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
# The receipt key is bound to the Part 1 handout, so the generator reads it.
DEFAULT_KOPI = ROOT.parent / "same-kopi-different-cup" / "distrib"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", default=os.environ.get("CHALLENGE_FLAG"))
    parser.add_argument(
        "--kopi-dir",
        type=Path,
        default=DEFAULT_KOPI,
        help="Same Kopi, Different Cup handout directory",
    )
    args = parser.parse_args()
    if not args.flag:
        parser.error("--flag or CHALLENGE_FLAG is required")
    DIST.mkdir(parents=True, exist_ok=True)
    generate_rain(DIST, args.flag, args.kopi_dir)
    print("Generated participant artifacts")


if __name__ == "__main__":
    main()
