"""Solve The Lift Only Goes Sideways: decode the firmware FSM and replay the CAN log."""

import struct
import sys
import zlib
from pathlib import Path

DIST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1] / "distrib"


def load_table(path):
    # .lift section: "LIFTST8" | u16 count | count*4 bytes ^ 0xA5 | u32 CRC32
    blob = path.read_bytes()
    start = blob.index(b"LIFTST8") + 7
    (count,) = struct.unpack_from("<H", blob, start)
    end = start + 2 + count * 4
    table = bytes(b ^ 0xA5 for b in blob[start + 2 : end])
    (stored_crc,) = struct.unpack_from("<I", blob, end)
    assert zlib.crc32(table) == stored_crc, "table CRC mismatch"
    # record = (old_state, new_state, button_mask, label)
    return {
        (old, mask): (new, label)
        for old, new, mask, label in struct.iter_unpack("<4B", table)
    }


def replay(path, fsm):
    state, labels = 0, []
    for line in path.read_text().splitlines()[1:]:
        _, can_id, data = line.split()
        if int(can_id, 16) != 0x321:
            continue
        hit = fsm.get((state, int(data[:2], 16)))
        if hit:  # unmatched presses leave the state unchanged
            state, label = hit
            labels.append(label)
    return labels


def load_card(path):
    lines = path.read_text().splitlines()[1:]
    return {
        int(k, 16): v
        for k, v in (ln.split("=", 1) for ln in lines if not ln.startswith("#"))
    }


def main():
    fsm = load_table(DIST / "controller_firmware.bin")
    labels = replay(DIST / "lift_can.log", fsm)
    card = load_card(DIST / "maintenance_card.txt")
    print("".join(card[label] for label in labels))


if __name__ == "__main__":
    main()
