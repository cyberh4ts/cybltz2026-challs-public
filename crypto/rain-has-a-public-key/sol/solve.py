"""Recover the weather station's signing key and open the sealed receipt.

The two reports were signed with nonces that differ by a known amount, so
subtracting their signature equations leaves the private key as the only
unknown. The receipt key also needs the first 16 keystream bytes from Same
Kopi, Different Cup.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORTS = ROOT / "distrib" / "rain_reports.json"
DEFAULT_KOPI = ROOT.parent / "same-kopi-different-cup" / "distrib"


def challenge(report: dict, q: int) -> int:
    blob = report["message"].encode() + b"|" + str(report["R"]).encode()
    return int.from_bytes(hashlib.sha256(blob).digest(), "big") % q


def recover_private_key(doc: dict, first: dict, second: dict) -> int:
    """Solve s2 - s1 = (k2 - k1) + (e2 - e1) * x for x, modulo q."""
    q = doc["q"]
    delta = (second["rainfall"] - first["rainfall"]) * 65537
    e1, e2 = challenge(first, q), challenge(second, q)
    return (second["s"] - first["s"] - delta) * pow(e2 - e1, -1, q) % q


def kopi_binding(kopi_dir: Path) -> bytes:
    """First 16 keystream bytes of the Part 1 known receipt."""
    receipts = dict(
        line.split("=", 1) for line in (kopi_dir / "receipts.txt").read_text().split()
    )
    known = (kopi_dir / "known_order.txt").read_bytes().rstrip(b"\r\n")
    keystream = bytes(p ^ c for p, c in zip(known, bytes.fromhex(receipts["known"])))
    return keystream[:16]


def open_seal(doc: dict, x: int, binding: bytes) -> bytes:
    key = hashlib.sha256(str(x).encode() + binding).digest()
    sealed = base64.b64decode(doc["sealed"])
    return bytes(c ^ key[i % len(key)] for i, c in enumerate(sealed))


def solve(reports: Path, kopi_dir: Path) -> str:
    doc = json.loads(reports.read_text())
    first, second = doc["reports"]
    x = recover_private_key(doc, first, second)
    if pow(doc["g"], x, doc["p"]) != doc["public"]:
        raise ValueError("recovered key does not match the public key")
    return open_seal(doc, x, kopi_binding(kopi_dir)).decode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reports", nargs="?", type=Path, default=DEFAULT_REPORTS)
    parser.add_argument(
        "--kopi-dir",
        type=Path,
        default=DEFAULT_KOPI,
        help="folder holding Part 1's known_order.txt and receipts.txt",
    )
    args = parser.parse_args()
    print(solve(args.reports, args.kopi_dir))


if __name__ == "__main__":
    main()
