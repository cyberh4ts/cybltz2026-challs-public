"""Join the WAV's labl fragments in cue sample-offset order and decode them."""

import base64
import struct
import sys
from pathlib import Path

WAV = Path(__file__).resolve().parents[1] / "distrib" / "soundcheck.wav"


def chunks(blob):
    # RIFF chunks: 4-byte ID, u32 LE size, body, plus a pad byte if size is odd.
    offset = 0
    while offset + 8 <= len(blob):
        kind = blob[offset : offset + 4]
        (size,) = struct.unpack_from("<I", blob, offset + 4)
        yield kind, blob[offset + 8 : offset + 8 + size]
        offset += 8 + size + (size & 1)


def main():
    blob = Path(sys.argv[1] if len(sys.argv) > 1 else WAV).read_bytes()
    assert blob[:4] == b"RIFF" and blob[8:12] == b"WAVE"

    offsets = {}
    labels = {}
    for kind, body in chunks(blob[12:]):
        if kind == b"cue ":
            (count,) = struct.unpack_from("<I", body)
            for i in range(count):
                # dwIdentifier, dwPosition, fccChunk, dwChunkStart, dwBlockStart, dwSampleOffset
                cue_id, _, _, _, _, sample = struct.unpack_from(
                    "<II4sIII", body, 4 + 24 * i
                )
                offsets[cue_id] = sample
        elif kind == b"LIST" and body[:4] == b"adtl":
            for sub, sub_body in chunks(body[4:]):
                if sub == b"labl":
                    (cue_id,) = struct.unpack_from("<I", sub_body)
                    labels[cue_id] = sub_body[4:].rstrip(b"\x00")

    joined = b"".join(labels[cue_id] for cue_id in sorted(offsets, key=offsets.get))
    print(base64.b64decode(joined).decode())


if __name__ == "__main__":
    main()
