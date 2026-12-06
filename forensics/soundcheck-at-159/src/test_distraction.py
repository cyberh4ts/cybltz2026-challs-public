"""The handout regenerates exactly, and only sample-offset order decodes the flag."""

import base64
import binascii
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from _offline_engine import generate_soundcheck

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
WAV = DIST / "soundcheck.wav"
FLAG = next(
    line.strip()[2:]
    for line in (ROOT / "challenge.yml").read_text(encoding="utf-8").splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)


def top_chunks(blob):
    offset = 12
    while offset < len(blob):
        (size,) = struct.unpack_from("<I", blob, offset + 4)
        yield offset, blob[offset : offset + 4], blob[offset + 8 : offset + 8 + size]
        offset += 8 + size + (size & 1)


def decodes_to_flag(fragments):
    try:
        return base64.b64decode(b"".join(fragments), validate=True) == FLAG.encode()
    except binascii.Error:
        return False


class SoundcheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blob = WAV.read_bytes()
        chunks = {
            kind: (offset, body)
            for offset, kind, body in top_chunks(cls.blob)
            if kind != b"LIST"
        }
        lists = [body for _, kind, body in top_chunks(cls.blob) if kind == b"LIST"]
        cue = chunks[b"cue "][1]
        cls.cues = [
            struct.unpack_from("<II4sIII", cue, 4 + 24 * i)
            for i in range(struct.unpack_from("<I", cue)[0])
        ]
        adtl = next(body for body in lists if body[:4] == b"adtl")
        cls.labels = []
        offset = 4
        while offset < len(adtl):
            (size,) = struct.unpack_from("<I", adtl, offset + 4)
            (cue_id,) = struct.unpack_from("<I", adtl, offset + 8)
            cls.labels.append((cue_id, adtl[offset + 12 : offset + 8 + size - 1], size))
            offset += 8 + size + (size & 1)
        cls.fragment = {cue_id: text for cue_id, text, _ in cls.labels}
        cls.info = next(body for body in lists if body[:4] == b"INFO")

    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_soundcheck(Path(tmp), FLAG)
            self.assertEqual(
                sorted(path.name for path in Path(tmp).iterdir()), ["soundcheck.wav"]
            )
            self.assertEqual(
                (Path(tmp) / "soundcheck.wav").read_bytes(), WAV.read_bytes()
            )

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_is_a_playable_two_minute_wav(self):
        with wave.open(str(WAV)) as audio:
            self.assertEqual(audio.getnframes() / audio.getframerate(), 119)
        self.assertNotIn(b"CYBLTZ2026", self.blob)
        self.assertNotIn(base64.b64encode(FLAG.encode()), self.blob)

    def test_sample_offset_order_decodes(self):
        order = [cue[0] for cue in sorted(self.cues, key=lambda cue: cue[5])]
        self.assertTrue(decodes_to_flag(self.fragment[cue_id] for cue_id in order))

    def test_naive_orders_fail(self):
        ledger = self.info.split(b"order: ")[1].rstrip(b"\x00").split(b",")
        naive = {
            "labl storage": [cue_id for cue_id, _, _ in self.labels],
            "cue storage": [cue[0] for cue in self.cues],
            "cue ID": sorted(self.fragment),
            "INFO ledger": [int(cue_id) for cue_id in ledger],
            "dwPosition": [cue[0] for cue in sorted(self.cues, key=lambda cue: cue[1])],
        }
        for name, order in naive.items():
            with self.subTest(name):
                self.assertFalse(
                    decodes_to_flag(self.fragment[cue_id] for cue_id in order)
                )

    def test_nested_labl_padding_is_present(self):
        self.assertTrue(any(size & 1 for _, _, size in self.labels))


if __name__ == "__main__":
    unittest.main()
