from pathlib import Path

from _offline_engine import generate_94_seconds

DIST = Path(__file__).resolve().parents[1] / "distrib"


def main():
    DIST.mkdir(parents=True, exist_ok=True)
    generate_94_seconds(DIST)
    print("Generated participant artifacts")


if __name__ == "__main__":
    main()
