"""Generator for the Orchid Has Two Shadows handout (masked shares in a registry)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import unicodedata
from pathlib import Path

ORCHID_MODULUS = 2**127 - 1
ORCHID_MASK_DOMAIN = b"ORCHID-SHARE-V2\x00"
ORCHID_CHECK_DOMAIN = b"ORCHID-CHECK-V2\x00"

# Lowercase and fullwidth-lowercase form a second genuine NFKC collision. The
# gateway does not casefold, and the commitment rejects this near miss.
IDENTITIES = [
    "IRIS",
    "ＯＲＣＨＩＤ",
    "AZALEA",
    "orchid",
    "LOTUS",
    "ORCHID",
    "ＪＡＳＭＩＮＥ",
    "ｏｒｃｈｉｄ",
]


def _xor(data: bytes, key: bytes) -> bytes:
    return bytes(value ^ key[index % len(key)] for index, value in enumerate(data))


def receipt_key(rain_dir: Path, kopi_dir: Path) -> bytes:
    """Rebuild the Part 2 receipt key from the two earlier public handouts."""
    rain = json.loads((rain_dir / "rain_reports.json").read_text(encoding="utf-8"))
    first, second = rain["reports"]
    q = rain["q"]

    def challenge(report: dict) -> int:
        blob = (
            report["message"].encode("utf-8") + b"|" + str(report["R"]).encode("ascii")
        )
        return int.from_bytes(hashlib.sha256(blob).digest(), "big") % q

    delta = (second["rainfall"] - first["rainfall"]) * 65537
    difference = (challenge(second) - challenge(first)) % q
    private = (second["s"] - first["s"] - delta) * pow(difference, -1, q) % q
    if pow(rain["g"], private, rain["p"]) != rain["public"]:
        raise ValueError("Part 2 recovered signing key failed public verification")

    receipts = dict(
        line.split("=", 1)
        for line in (kopi_dir / "receipts.txt").read_text(encoding="ascii").splitlines()
    )
    plain = (kopi_dir / "known_order.txt").read_bytes().rstrip(b"\r\n")
    cipher = bytes.fromhex(receipts["known"])
    if len(plain) != len(cipher) or len(plain) < 16:
        raise ValueError("Part 1 known receipt cannot supply the 16-byte binding")
    binding = bytes(a ^ b for a, b in zip(plain, cipher))[:16]
    return hashlib.sha256(str(private).encode("ascii") + binding).digest()


def _mask(key: bytes, canonical: str) -> int:
    digest = hmac.new(
        key, ORCHID_MASK_DOMAIN + canonical.encode("utf-8"), hashlib.sha256
    ).digest()
    return int.from_bytes(digest, "big") % ORCHID_MODULUS


def generate_orchid(dist: Path, flag: str, rain_dir: Path, kopi_dir: Path) -> None:
    key = receipt_key(rain_dir, kopi_dir)
    flag_bytes = flag.encode("utf-8")

    def scalar(label: bytes, identity: str = "") -> int:
        digest = hashlib.sha256(
            label + b"\x00" + flag_bytes + b"\x00" + identity.encode("utf-8")
        ).digest()
        return int.from_bytes(digest, "big") % ORCHID_MODULUS

    secret = scalar(b"orchid-target-secret-v2")
    slope = scalar(b"orchid-target-slope-v2")
    if slope == 0:
        raise ValueError("target polynomial is constant")
    rows = []
    for slot, raw in enumerate(IDENTITIES, 1):
        canonical = unicodedata.normalize("NFKC", raw)
        if canonical == "ORCHID":
            vault_secret, vault_slope = secret, slope
        else:
            vault_secret = scalar(b"orchid-decoy-secret-v2", canonical)
            vault_slope = scalar(b"orchid-decoy-slope-v2", canonical)
        share = (vault_secret + vault_slope * slot) % ORCHID_MODULUS
        rows.append(
            {
                "slot": slot,
                "raw_identity": raw,
                "masked_share": share ^ _mask(key, canonical),
            }
        )
    secret_bytes = secret.to_bytes(16, "big")
    transcript = {
        "modulus": ORCHID_MODULUS,
        "registry": rows,
        "secret_commitment": hashlib.sha256(
            ORCHID_CHECK_DOMAIN + secret_bytes
        ).hexdigest(),
        "sealed": base64.b64encode(
            _xor(flag_bytes, hashlib.sha256(secret_bytes).digest())
        ).decode("ascii"),
    }
    # Tab indentation matches the repository's JSON formatter; write_bytes keeps
    # the handout LF-only on every platform.
    (dist / "orchid_transcript.json").write_bytes(
        (json.dumps(transcript, indent="\t", ensure_ascii=False) + "\n").encode("utf-8")
    )
