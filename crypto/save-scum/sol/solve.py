#!/usr/bin/env python3
"""Forge a Save Scum save with enough coins for the flag. Standard library only.

Usage: python sol/solve.py http://<CHALLENGE_HOST>:22023
"""

import base64
import json
import sys
import urllib.error
import urllib.request

NONCE_BYTES = 16
COINS = 9_999_999_999


def compact(obj: dict) -> bytes:
    return json.dumps(obj, separators=(",", ":")).encode()


def post(base: str, path: str, body: dict) -> dict:
    req = urllib.request.Request(
        f"{base}/api/{path}",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return json.load(res)
    except urllib.error.HTTPError as err:
        sys.exit(f"{path}: {err.code} {err.read().decode()}")


def forge(save: str, state: dict) -> str:
    raw = base64.b64decode(save)
    nonce, ct = raw[:NONCE_BYTES], raw[NONCE_BYTES:]
    # The server encrypts compact JSON, and `state` is that JSON parsed back.
    old = compact(state)
    assert len(old) == len(ct), "state doesn't match the ciphertext length"

    # The keystream only covers len(ct) bytes, so the forged save can't be longer.
    # Shortening the name frees the room for a 10-digit coin count.
    new = compact({**state, "name": "g", "coins": COINS})
    assert len(new) <= len(old), "forged save is longer than the known keystream"

    keystream = bytes(c ^ p for c, p in zip(ct, old))
    forged = bytes(k ^ p for k, p in zip(keystream, new))
    return base64.b64encode(nonce + forged).decode()


def main() -> None:
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:22023").rstrip("/")
    fresh = post(base, "new", {})
    print("plaintext:", compact(fresh["state"]).decode())

    forged = forge(fresh["save"], fresh["state"])
    loaded = post(base, "haul", {"save": forged})
    print("server decrypted:", compact(loaded["state"]).decode())

    print(post(base, "buy", {"save": loaded["save"], "item": "flag"})["flag"])


if __name__ == "__main__":
    main()
