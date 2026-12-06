"""Generator for The Rain Has a Public Key handout (related-nonce signatures)."""

from __future__ import annotations

import base64
import hashlib
import json
import math
from pathlib import Path

P_RAIN = 115792089237316195423570985008687907853269984665640564039457584008318348238507
Q_RAIN = 57896044618658097711785492504343953926634992332820282019728792004159174119253
G_RAIN = 4
X_RAIN = 17151493350269726687387740635858725324408677815697464406168450594924795787459
K1_RAIN = 16218569210052918814258650948719137406740610986411044953178267255589999177863


def _xor(data: bytes, key: bytes) -> bytes:
    return bytes(value ^ key[index % len(key)] for index, value in enumerate(data))


def kopi_binding(kopi_dir: Path) -> bytes:
    """First 16 keystream bytes of the Same Kopi, Different Cup known receipt."""
    receipts = dict(
        line.split("=", 1)
        for line in (kopi_dir / "receipts.txt").read_text(encoding="ascii").splitlines()
    )
    known_plain = (kopi_dir / "known_order.txt").read_bytes().rstrip(b"\r\n")
    known_cipher = bytes.fromhex(receipts["known"])
    if len(known_plain) != len(known_cipher) or len(known_plain) < 16:
        raise ValueError("Part 1 known receipt does not cover the 16-byte binding")
    return bytes(plain ^ cipher for plain, cipher in zip(known_plain, known_cipher))[
        :16
    ]


def _challenge(message: str, commitment: int) -> int:
    blob = message.encode("utf-8") + b"|" + str(commitment).encode("ascii")
    return int.from_bytes(hashlib.sha256(blob).digest(), "big") % Q_RAIN


def generate_rain(dist: Path, flag: str, kopi_dir: Path) -> None:
    private = X_RAIN
    public = pow(G_RAIN, private, P_RAIN)
    rain1, rain2 = 0, 7
    nonce1 = K1_RAIN
    delta = (rain2 - rain1) * 65537
    nonce2 = (nonce1 + delta) % Q_RAIN
    reports = []
    samples = [
        ("02:05:00", rain1, nonce1),
        ("02:05:17", rain2, nonce2),
    ]
    for timestamp, rainfall, nonce in samples:
        message = f"{timestamp}|rain_mm={rainfall}"
        commitment = pow(G_RAIN, nonce, P_RAIN)
        e = _challenge(message, commitment)
        response = (nonce + e * private) % Q_RAIN
        reports.append(
            {
                "message": message,
                "rainfall": rainfall,
                "R": commitment,
                "s": response,
            }
        )
    difference = _challenge(reports[1]["message"], reports[1]["R"]) - _challenge(
        reports[0]["message"], reports[0]["R"]
    )
    if math.gcd(difference % Q_RAIN, Q_RAIN) != 1:
        raise ValueError("signature challenge difference is not invertible")
    key = hashlib.sha256(str(private).encode("ascii") + kopi_binding(kopi_dir)).digest()
    document = {
        "p": P_RAIN,
        "q": Q_RAIN,
        "g": G_RAIN,
        "public": public,
        "reports": reports,
        "sealed": base64.b64encode(_xor(flag.encode(), key)).decode(),
    }
    # Tab indentation matches the repository's JSON formatter; write_bytes keeps
    # the handout LF-only on every platform.
    (dist / "rain_reports.json").write_bytes(
        (json.dumps(document, indent="\t") + "\n").encode()
    )
