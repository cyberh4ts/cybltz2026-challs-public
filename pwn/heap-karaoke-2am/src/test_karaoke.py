#!/usr/bin/env python3
"""Regression checks against the local Docker service on port 22014.

Bring the service up first:

    docker compose up --build -d

then run ``python src/test_karaoke.py`` from the challenge directory.
"""

from __future__ import annotations

import hashlib
import re
import socket
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sol"))

from solve import (  # noqa: E402
    ANCHOR_ID,
    CUE_ID,
    build_payload,
    chunk,
    cue_chunk,
    encore_chunk,
    fmt_chunk,
    good_data,
    list_adtl,
    score_fingerprint,
    solve,
    wav,
)

PORT = 22014
BINARY = ROOT / "distrib" / "karaoke"
FLAG = re.search(
    rb"(?m)^[ \t]*-[ \t]+(CYBLTZ2026\{[^}\r\n]+\})[ \t]*\r?$",
    (ROOT / "challenge.yml").read_bytes(),
).group(1)
FLAG_RE = re.compile(rb"CYBLTZ2026\{[^}]+\}")


def hosted(wav_bytes: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", PORT), timeout=5) as sock:
        sock.sendall(str(len(wav_bytes)).encode() + b"\n" + wav_bytes)
        sock.shutdown(socket.SHUT_WR)
        out = b""
        while part := sock.recv(4096):
            out += part
    return out


def isolated(wav_bytes: bytes, flag: str | None) -> bytes:
    image = subprocess.check_output(
        ["docker", "compose", "images", "-q", "chall"], cwd=ROOT, text=True
    ).strip()
    assert image, "service image not found; is `docker compose up` running?"
    command = ["docker", "run", "--rm", "-i"]
    if flag is not None:
        command += ["-e", f"FLAG={flag}"]
    command += ["--entrypoint", "/home/ctf/karaoke", image]
    result = subprocess.run(
        command,
        input=str(len(wav_bytes)).encode() + b"\n" + wav_bytes,
        capture_output=True,
        timeout=15,
    )
    return result.stdout + result.stderr


class HeapKaraokeTests(unittest.TestCase):
    def test_canonical_solve_on_fresh_workers(self) -> None:
        for run in range(50):
            with self.subTest(run=run):
                self.assertEqual(solve("127.0.0.1", PORT).encode(), FLAG)

    def test_public_samples_and_score_gate(self) -> None:
        good = hosted((ROOT / "distrib/sample_good.wav").read_bytes())
        bad = hosted((ROOT / "distrib/sample_bad.wav").read_bytes())
        near = hosted((ROOT / "distrib/sample_near_miss.wav").read_bytes())
        false_encore = hosted((ROOT / "distrib/sample_false_encore.wav").read_bytes())
        self.assertIn(b"warmup chorus canary", good)
        self.assertNotIn(FLAG, good)
        for output in (bad, near):
            self.assertIn(b"score rejected", output)
            self.assertNotIn(FLAG, output)
        self.assertIn(b"encore off-key", false_encore)
        self.assertNotIn(FLAG, false_encore)

    def test_active_label_guard_binds_current_text(self) -> None:
        payload = build_payload().replace(
            b"LYR:second chorus survives", b"LYR:second chorus surviveS"
        )
        output = hosted(payload)
        self.assertIn(b"encore off-key", output)
        self.assertNotIn(FLAG, output)

    def test_history_guard_binds_original_label(self) -> None:
        payload = build_payload().replace(b"LYR:AAAA", b"LYR:BAAA", 1)
        output = hosted(payload)
        self.assertIn(b"encore setlist mismatch", output)
        self.assertNotIn(FLAG, output)

    def test_no_duplicate_label_does_not_leak(self) -> None:
        first = b"LYR:ordinary chorus"
        anchor = b"LYR:anchor beat marker"
        labels = [(CUE_ID, first), (ANCHOR_ID, anchor)]
        score_key = score_fingerprint(good_data(), 2)
        payload = wav(
            [
                fmt_chunk(),
                cue_chunk([(CUE_ID, 64), (ANCHOR_ID, 512)]),
                list_adtl(labels),
                chunk(b"data", good_data()),
                encore_chunk(CUE_ID, score_key, len(labels), first, labels),
            ]
        )
        output = hosted(payload)
        self.assertIn(b"encore cue 7: LYR:ordinary chorus", output)
        self.assertNotIn(FLAG, output)

    def test_wrong_sized_old_label_does_not_reclaim_secret(self) -> None:
        old = b"LYR:" + b"A" * 75 + b" "  # not the 256-byte size class
        active = b"LYR:second chorus survives"
        anchor = b"LYR:anchor beat marker"
        labels = [(CUE_ID, old), (ANCHOR_ID, anchor), (CUE_ID, active)]
        score_key = score_fingerprint(good_data(), 2)
        payload = wav(
            [
                fmt_chunk(),
                cue_chunk([(CUE_ID, 64), (ANCHOR_ID, 512)]),
                list_adtl(labels),
                chunk(b"data", good_data()),
                encore_chunk(CUE_ID, score_key, len(labels), active, labels),
            ]
        )
        self.assertNotIn(FLAG, hosted(payload))

    def test_flag_is_runtime_only(self) -> None:
        payload = build_payload()
        alternate = "CYBLTZ2026{runtime_alternate_value}"
        self.assertIn(alternate.encode(), isolated(payload, alternate))
        self.assertIn(b"FLAG is not configured", isolated(payload, None))
        self.assertNotIn(b"CYBLTZ2026{", BINARY.read_bytes())
        for sample in (ROOT / "distrib").glob("*.wav"):
            self.assertIsNone(FLAG_RE.search(sample.read_bytes()))

    def test_hosted_binary_is_exact_public_binary(self) -> None:
        remote = subprocess.check_output(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "chall",
                "sha256sum",
                "/home/ctf/karaoke",
            ],
            cwd=ROOT,
            text=True,
        ).split()[0]
        self.assertEqual(remote, hashlib.sha256(BINARY.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main(verbosity=2)
