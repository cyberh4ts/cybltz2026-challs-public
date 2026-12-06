"""Tests for the Tessera credential primitive.

These guard the two facts the challenge depends on: a correctly computed
credential verifies (the service works for legitimate clients), and the
all-zero attack actually lands for roughly 1 in 256 session keys (the bug
is present and the intended solve is feasible).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from crypto import (  # noqa: E402
    compute_credential,
    compute_session_key,
    derive_key,
    verify_credential,
)


def test_legitimate_credential_verifies():
    shared = derive_key("device01", "correct horse battery staple")
    client_challenge = b"\x11\x22\x33\x44\x55\x66\x77\x88"
    server_challenge = b"\xaa\xbb\xcc\xdd\xee\xff\x00\x11"
    session_key = compute_session_key(shared, client_challenge, server_challenge)
    credential = compute_credential(session_key, client_challenge)
    assert verify_credential(client_challenge, server_challenge, credential, shared)


def test_wrong_credential_rejected():
    shared = derive_key("device01", "correct horse battery staple")
    client_challenge = b"\x11\x22\x33\x44\x55\x66\x77\x88"
    server_challenge = b"\xaa\xbb\xcc\xdd\xee\xff\x00\x11"
    assert not verify_credential(
        client_challenge, server_challenge, b"\x00" * 8, shared
    )


def test_all_zero_attack_lands_near_one_in_256():
    """An all-zero challenge + all-zero credential authenticates for ~1/256 of
    session keys. Sweep enough server challenges that at least one must hit."""
    shared = derive_key("admin", "unknown-to-attacker")
    zero = b"\x00" * 8
    trials = 4096
    hits = sum(
        verify_credential(zero, i.to_bytes(8, "big"), zero, shared)
        for i in range(trials)
    )
    # Expected ~16 hits over 4096; assert the mechanism works at all and is
    # within a loose band so a broken implementation (0 hits, or always-true)
    # is caught.
    assert 1 <= hits <= 200
