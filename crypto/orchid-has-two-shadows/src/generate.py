import argparse
import os
from pathlib import Path

from _offline_engine import generate_orchid

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
# The shares are masked with the Part 2 receipt key, which is rebuilt from the
# two earlier public handouts.
DEFAULT_RAIN = ROOT.parent / "rain-has-a-public-key" / "distrib"
DEFAULT_KOPI = ROOT.parent / "same-kopi-different-cup" / "distrib"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", default=os.environ.get("CHALLENGE_FLAG"))
    parser.add_argument(
        "--rain-dir",
        type=Path,
        default=DEFAULT_RAIN,
        help="The Rain Has a Public Key handout directory",
    )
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
    generate_orchid(DIST, args.flag, args.rain_dir, args.kopi_dir)
    print("Generated participant artifacts")


if __name__ == "__main__":
    main()
