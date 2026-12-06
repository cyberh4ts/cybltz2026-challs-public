"""Challenge-response credential computation for Tessera.

A client proves possession of its shared secret by encrypting a short
challenge with a per-session key. The session key mixes the shared secret
with both the client- and server-chosen challenges, so it is different for
every handshake. The transform used is AES in CFB8 (8-bit cipher feedback)
mode with a fixed all-zero IV.
"""

import hashlib
import hmac
import os

from Crypto.Cipher import AES

ZERO_IV = b"\x00" * 16


def derive_key(username: str, password: str) -> bytes:
    """Shared secret for an account, derived from its credentials."""
    return hashlib.sha256((password + username).encode("utf-8")).digest()[:16]


def generate_server_challenge() -> bytes:
    return os.urandom(8)


def compute_session_key(
    shared_key: bytes, client_challenge: bytes, server_challenge: bytes
) -> bytes:
    """Per-handshake key. Changes every time the server challenge changes."""
    return hashlib.sha256(shared_key + client_challenge + server_challenge).digest()[
        :16
    ]


def compute_credential(session_key: bytes, challenge: bytes) -> bytes:
    """Encrypt an 8-byte challenge with AES-CFB8 under a fixed zero IV."""
    if len(challenge) != 8:
        raise ValueError("Challenge must be exactly 8 bytes")
    cipher = AES.new(session_key, AES.MODE_CFB, iv=ZERO_IV, segment_size=8)
    return cipher.encrypt(challenge)


def verify_credential(
    client_challenge: bytes,
    server_challenge: bytes,
    client_credential: bytes,
    shared_key: bytes,
) -> bool:
    session_key = compute_session_key(shared_key, client_challenge, server_challenge)
    expected = compute_credential(session_key, client_challenge)
    return hmac.compare_digest(client_credential, expected)
