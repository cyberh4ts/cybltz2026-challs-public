#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sol"))

from solve import (  # noqa: E402
    ANCHOR_ID,
    CUE_ID,
    cue_chunk,
    data_chunk,
    encore_chunk,
    fmt_chunk,
    good_data,
    list_adtl,
    score_fingerprint,
    wav,
)

PUBLIC_LEAD = b"LYR:[warmup chorus canary - not a flag] sample"
PUBLIC_ANCHOR = b"LYR:anchor beat marker"


def build_sample(good: bool) -> bytes:
    cue_entries = [(CUE_ID, 64), (ANCHOR_ID, 512)]
    labels = [(CUE_ID, PUBLIC_LEAD), (ANCHOR_ID, PUBLIC_ANCHOR)]
    score_key = score_fingerprint(good_data(), cue_count=len(cue_entries))
    return wav(
        [
            fmt_chunk(),
            cue_chunk(cue_entries),
            list_adtl(labels),
            data_chunk(good),
            encore_chunk(
                CUE_ID,
                score_key,
                label_count=len(labels),
                active_label=PUBLIC_LEAD,
                labels=labels,
            ),
        ]
    )


def build_near_miss() -> bytes:
    """Good-looking audio with a cue one sample off the required beat grid."""
    cue_entries = [(CUE_ID, 65), (ANCHOR_ID, 512)]
    labels = [(CUE_ID, PUBLIC_LEAD), (ANCHOR_ID, PUBLIC_ANCHOR)]
    score_key = score_fingerprint(good_data(), cue_count=len(cue_entries))
    return wav(
        [
            fmt_chunk(),
            cue_chunk(cue_entries),
            list_adtl(labels),
            data_chunk(True),
            encore_chunk(
                CUE_ID,
                score_key,
                label_count=len(labels),
                active_label=PUBLIC_LEAD,
                labels=labels,
            ),
        ]
    )


def build_false_encore() -> bytes:
    """A passing track whose apparent encore has an invalid current-state guard."""
    sample = bytearray(build_sample(True))
    enco = sample.rfind(b"enco")
    assert enco >= 0
    sample[enco + 12] ^= 1
    return bytes(sample)


def main() -> int:
    distrib = ROOT / "distrib"
    distrib.mkdir(parents=True, exist_ok=True)
    (distrib / "sample_good.wav").write_bytes(build_sample(True))
    (distrib / "sample_bad.wav").write_bytes(build_sample(False))
    (distrib / "sample_near_miss.wav").write_bytes(build_near_miss())
    (distrib / "sample_false_encore.wav").write_bytes(build_false_encore())
    print("generated distrib/sample_good.wav")
    print("generated distrib/sample_bad.wav")
    print("generated distrib/sample_near_miss.wav")
    print("generated distrib/sample_false_encore.wav")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
