"""Generator for the Same Kopi, Different Cup handout (receipts sharing a keystream)."""

from __future__ import annotations

import hashlib
from pathlib import Path

KNOWN_ORDER = b"ORDER|table=07|drink=kopi-o-kosong|status=paid|"
DAY_ORDERS = {
    "morning": b"ORDER|table=03|drink=teh-c|status=paid|",
    "noon": b"ORDER|table=11|drink=milo|status=void|",
}


def _xor(data: bytes, key: bytes) -> bytes:
    return bytes(value ^ key[index % len(key)] for index, value in enumerate(data))


def generate_kopi(dist: Path, flag: str) -> None:
    # The terminal restarts the same keystream for every receipt.
    key = hashlib.sha256(b"afterlight-kopi-stick-2602").digest() * 4
    lines = [f"known={_xor(KNOWN_ORDER, key).hex()}"]
    for label, item in DAY_ORDERS.items():
        lines.append(f"{label}={_xor(item, key).hex()}")
    lines.append(f"midnight={_xor(flag.encode(), key).hex()}")
    # write_bytes keeps the handout LF-only on every platform.
    (dist / "receipts.txt").write_bytes("".join(f"{line}\n" for line in lines).encode())
    (dist / "known_order.txt").write_bytes(KNOWN_ORDER + b"\n")
