"""Recover the Orchid secret from two registry rows that are one operator.

The shares are masked with the receipt key from The Rain Has a Public Key, so
that key is rebuilt first. Rows whose names normalise to the same identity are
points on one line; the line's value at slot zero is the secret.
"""

import argparse
import base64
import hashlib
import hmac
import json
import unicodedata
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TRANSCRIPT = ROOT / "distrib" / "orchid_transcript.json"
DEFAULT_RAIN = ROOT.parent / "rain-has-a-public-key" / "distrib"
DEFAULT_KOPI = ROOT.parent / "same-kopi-different-cup" / "distrib"


def receipt_key(rain_dir: Path, kopi_dir: Path) -> bytes:
    """Parts 1 and 2: SHA256(decimal(x) || first 16 keystream bytes)."""
    rain = json.loads((rain_dir / "rain_reports.json").read_text())
    q = rain["q"]
    first, second = rain["reports"]

    def challenge(report):
        blob = report["message"].encode() + b"|" + str(report["R"]).encode()
        return int.from_bytes(hashlib.sha256(blob).digest(), "big") % q

    delta = (second["rainfall"] - first["rainfall"]) * 65537
    difference = challenge(second) - challenge(first)
    x = (second["s"] - first["s"] - delta) * pow(difference, -1, q) % q
    if pow(rain["g"], x, rain["p"]) != rain["public"]:
        raise ValueError("recovered signing key does not match the public key")

    receipts = dict(
        line.split("=", 1) for line in (kopi_dir / "receipts.txt").read_text().split()
    )
    known = (kopi_dir / "known_order.txt").read_bytes().rstrip(b"\r\n")
    keystream = bytes(p ^ c for p, c in zip(known, bytes.fromhex(receipts["known"])))
    return hashlib.sha256(str(x).encode() + keystream[:16]).digest()


def unmask(doc: dict, key: bytes) -> dict[str, list[tuple[int, int]]]:
    """Group the unmasked (slot, share) points by NFKC-normalised identity."""
    groups = {}
    for row in doc["registry"]:
        canonical = unicodedata.normalize("NFKC", row["raw_identity"])
        digest = hmac.new(
            key, b"ORCHID-SHARE-V2\x00" + canonical.encode(), hashlib.sha256
        ).digest()
        mask = int.from_bytes(digest, "big") % doc["modulus"]
        groups.setdefault(canonical, []).append(
            (row["slot"], row["masked_share"] ^ mask)
        )
    return groups


def secret_at_zero(first: tuple[int, int], second: tuple[int, int], p: int) -> int:
    """The line through two points, evaluated at slot zero."""
    (x1, y1), (x2, y2) = first, second
    slope = (y2 - y1) * pow(x2 - x1, -1, p) % p
    return (y1 - slope * x1) % p


def matches_commitment(doc: dict, secret: int) -> bool:
    check = hashlib.sha256(b"ORCHID-CHECK-V2\x00" + secret.to_bytes(16, "big"))
    return check.hexdigest() == doc["secret_commitment"]


def open_seal(doc: dict, secret: int) -> bytes:
    key = hashlib.sha256(secret.to_bytes(16, "big")).digest()
    sealed = base64.b64decode(doc["sealed"])
    return bytes(c ^ key[i % len(key)] for i, c in enumerate(sealed))


def solve(transcript: Path, rain_dir: Path, kopi_dir: Path) -> str:
    doc = json.loads(transcript.read_text(encoding="utf-8"))
    groups = unmask(doc, receipt_key(rain_dir, kopi_dir))
    for points in groups.values():
        for first, second in combinations(points, 2):
            secret = secret_at_zero(first, second, doc["modulus"])
            if matches_commitment(doc, secret):
                return open_seal(doc, secret).decode()
    raise ValueError("no pair of rows matches the commitment")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transcript", nargs="?", type=Path, default=DEFAULT_TRANSCRIPT)
    parser.add_argument(
        "--rain-dir",
        type=Path,
        default=DEFAULT_RAIN,
        help="folder holding Part 2's rain_reports.json",
    )
    parser.add_argument(
        "--kopi-dir",
        type=Path,
        default=DEFAULT_KOPI,
        help="folder holding Part 1's known_order.txt and receipts.txt",
    )
    args = parser.parse_args()
    print(solve(args.transcript, args.rain_dir, args.kopi_dir))


if __name__ == "__main__":
    main()
