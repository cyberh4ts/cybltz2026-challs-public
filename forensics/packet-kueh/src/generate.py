import argparse
import os
from pathlib import Path

from _offline_engine import generate_packet_kueh

DIST = Path(__file__).resolve().parents[1] / "distrib"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--flag", default=os.environ.get("CHALLENGE_FLAG"))
    args = parser.parse_args()
    if not args.flag:
        parser.error("--flag or CHALLENGE_FLAG is required")
    DIST.mkdir(parents=True, exist_ok=True)
    generate_packet_kueh(DIST, args.flag)
    print("Generated participant artifacts")


if __name__ == "__main__":
    main()
