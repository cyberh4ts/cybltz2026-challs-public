"""Singlish as a Service solver: build the token codebook from the current cards, expand midnight."""

import argparse
from pathlib import Path

DIST = Path(__file__).resolve().parents[1] / "distrib"


def codebook(cards_path):
    """Map each code token to its plain atom, skipping retired cards."""
    lines = cards_path.read_text(encoding="utf-8").splitlines()
    book = {}
    for plain_line, code_line in zip(lines[::2], lines[1::2]):
        if "(RETIRED)" in plain_line:
            continue
        plain = plain_line.split("PLAIN:", 1)[1].strip().split("|")
        code = code_line.split("CODE:", 1)[1].strip().split("|")
        book.update(zip(code, plain))
    return book


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "dist",
        nargs="?",
        type=Path,
        default=DIST,
        help="directory with the two handout files",
    )
    args = parser.parse_args()
    book = codebook(args.dist / "phrase_cards.txt")
    tokens = (args.dist / "midnight.sas").read_text(encoding="utf-8").strip().split("|")
    print("".join(book[token] for token in tokens))


if __name__ == "__main__":
    main()
