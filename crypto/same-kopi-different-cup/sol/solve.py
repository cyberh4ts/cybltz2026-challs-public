"""Recover the midnight order from receipts that share one keystream.

`known_order.txt` is the plaintext of the `known=` receipt, so XORing the two
gives the keystream, and every receipt starts that keystream from byte zero.
"""

import argparse
from pathlib import Path

DEFAULT_DIST = Path(__file__).resolve().parents[1] / "distrib"


def xor(left: bytes, right: bytes) -> bytes:
    return bytes(a ^ b for a, b in zip(left, right))


def read_receipts(path: Path) -> dict[str, bytes]:
    receipts = {}
    for line in path.read_text(encoding="ascii").splitlines():
        label, encoded = line.split("=", 1)
        receipts[label] = bytes.fromhex(encoded)
    return receipts


def recover_keystream(dist: Path) -> bytes:
    receipts = read_receipts(dist / "receipts.txt")
    # Only the line ending comes off; the order text itself is the plaintext.
    known = (dist / "known_order.txt").read_bytes().rstrip(b"\r\n")
    if len(known) != len(receipts["known"]):
        raise ValueError("known order and known receipt differ in length")
    return xor(known, receipts["known"])


def decrypt(dist: Path, label: str) -> bytes:
    keystream = recover_keystream(dist)
    receipt = read_receipts(dist / "receipts.txt")[label]
    if len(receipt) > len(keystream):
        raise ValueError(f"{label} is longer than the recovered keystream")
    return xor(receipt, keystream)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", nargs="?", type=Path, default=DEFAULT_DIST)
    parser.add_argument(
        "--all", action="store_true", help="decrypt every receipt, not just midnight"
    )
    args = parser.parse_args()
    if args.all:
        for label in read_receipts(args.dist / "receipts.txt"):
            print(f"{label}: {decrypt(args.dist, label).decode()}")
    else:
        print(decrypt(args.dist, "midnight").decode())


if __name__ == "__main__":
    main()
