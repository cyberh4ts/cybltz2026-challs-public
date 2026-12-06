"""Builds the victim's database.db with the flag from challenge.yml."""

import re
import sqlite3
import sys
from pathlib import Path

CHALLENGE = Path(__file__).resolve().parent.parent / "challenge.yml"


def read_flag() -> str:
    match = re.search(r"^\s*-\s*(CYBLTZ2026\{[^}]+\})\s*$", CHALLENGE.read_text(), re.M)
    if not match:
        sys.exit("no flag found in challenge.yml")
    return match.group(1)


def main(out: Path) -> None:
    out.unlink(missing_ok=True)
    with sqlite3.connect(out) as db:
        db.execute("CREATE TABLE flag (value TEXT NOT NULL)")
        db.execute("INSERT INTO flag (value) VALUES (?)", (read_flag(),))
    print(f"wrote {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
