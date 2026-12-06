"""Generate the Soundcheck at 1:59 handout."""

from __future__ import annotations

import base64
import struct
from pathlib import Path

# Performance order. The cue and labl records are stored in two other orders,
# and the INFO ledger lists the IDs numerically, so none of those decode.
PLAYBACK_IDS = [53, 97, 11, 71, 29, 89, 41, 7, 61, 19]
CUE_ORDER = [41, 19, 71, 53, 89, 7, 61, 11, 97, 29]
LABEL_ORDER = [97, 29, 61, 41, 7, 53, 19, 71, 11, 89]
SAMPLE_RATE = 8000
SECONDS = 119


def _chunks(data: bytes, count: int) -> list[bytes]:
    size, extra = divmod(len(data), count)
    out = []
    offset = 0
    for index in range(count):
        take = size + (1 if index < extra else 0)
        out.append(data[offset : offset + take])
        offset += take
    return out


def _riff_chunk(kind: bytes, body: bytes) -> bytes:
    return (
        kind + struct.pack("<I", len(body)) + body + (b"\x00" if len(body) % 2 else b"")
    )


def generate_soundcheck(dist: Path, flag: str) -> None:
    encoded = base64.b64encode(flag.encode("utf-8"))
    offsets = {
        cue_id: (5 + 11 * index) * SAMPLE_RATE
        for index, cue_id in enumerate(PLAYBACK_IDS)
    }
    assert len(PLAYBACK_IDS) == len(set(PLAYBACK_IDS)) == 10
    assert set(CUE_ORDER) == set(LABEL_ORDER) == set(PLAYBACK_IDS)
    orders = [PLAYBACK_IDS, CUE_ORDER, LABEL_ORDER, sorted(PLAYBACK_IDS)]
    assert all(orders.count(order) == 1 for order in orders)
    labels = dict(zip(PLAYBACK_IDS, _chunks(encoded, len(PLAYBACK_IDS)), strict=True))
    assert all(labels.values())

    fmt = struct.pack("<HHIIHH", 1, 1, SAMPLE_RATE, SAMPLE_RATE, 1, 8)
    cue = struct.pack("<I", len(CUE_ORDER))
    for cue_id in CUE_ORDER:
        cue += struct.pack("<II4sIII", cue_id, 0, b"data", 0, 0, offsets[cue_id])
    adtl = b"adtl"
    for cue_id in LABEL_ORDER:
        adtl += _riff_chunk(
            b"labl", struct.pack("<I", cue_id) + labels[cue_id] + b"\x00"
        )
    # The 1:59 recording is a two-level test tone, not intelligible speech.
    data = bytes(
        128 + ((index // 100) % 2) * 35 for index in range(SECONDS * SAMPLE_RATE)
    )
    # A session note, not an adtl label: its numeric ordering is a tempting
    # alternative but has no cue IDs or sample offsets to back it.
    info = (
        b"INFO"
        + _riff_chunk(b"INAM", b"1:59 scratch take\x00")
        + _riff_chunk(
            b"ICMT", b"Rehearsal ledger order: 7,11,19,29,41,53,61,71,89,97\x00"
        )
    )
    body = (
        b"WAVE"
        + _riff_chunk(b"fmt ", fmt)
        + _riff_chunk(b"LIST", adtl)
        + _riff_chunk(b"cue ", cue)
        + _riff_chunk(b"data", data)
        + _riff_chunk(b"LIST", info)
    )
    (dist / "soundcheck.wav").write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
