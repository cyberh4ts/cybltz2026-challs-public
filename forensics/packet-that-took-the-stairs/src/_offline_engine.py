"""Generator for The Packet That Took the Stairs."""

import itertools
import math
import struct
import zlib
from pathlib import Path

# Established in 94 Seconds Earlier: incident 7319 in lobby-east started at
# this security-desk time and lasted 94 seconds.
CASE_ID = 7319
DESK_START_MS = 1_782_902_525_000
DURATION_MS = 94_000

DESK = bytes((10, 26, 3, 80))
GATEWAY = bytes((10, 26, 3, 1))
# Every maintenance host stamps its datagram with the same IPv4 ID, so the ID
# alone does not identify a datagram.
STAIR_ID = 0x94AA
# One fragment-offset unit per fragment: the smallest step the tunnel can take.
FRAGMENT_BYTES = 8
SLOT_US = 40_000

# Receipts of the records that are not the answer. They are the same length
# and style as the flag so nothing but the record fields tells them apart.
READINESS_RECEIPT = "CYBLTZ2026{l0w_M7U_l0ng_w4y_d0wn_n0w}"
# The other incidents on the security desk in 94 Seconds Earlier:
# case ID -> (zone, desk start, duration, receipt)
OTHER_INCIDENTS = {
    7104: (
        "atrium",
        1_782_902_400_123,
        94_000,
        "CYBLTZ2026{0n3_5741r_47_4_71m3_pl345}",
    ),
    7350: (
        "lobby-east",
        DESK_START_MS,
        87_000,
        "CYBLTZ2026{0ff5375_c0m3_1n_31gh75_0K}",
    ),
    7421: (
        "lobby-west",
        DESK_START_MS,
        94_000,
        "CYBLTZ2026{r3453mbl3_b3f0r3_y0u_r34d}",
    ),
    7991: (
        "lobby-east",
        DESK_START_MS - 86_400_000,
        94_000,
        "CYBLTZ2026{m0r3_fr4gm3n75_b17_w45_0N}",
    ),
}
# Sending hosts in address order from 10.26.3.21: (case ID, copy). Copy None
# is the record as sent; a number is a damaged copy. The genuine record is
# neither the first nor the last copy of its incident to arrive.
SENDERS = [
    (7421, None),
    (CASE_ID, 0),
    (7350, 0),
    (CASE_ID, 1),
    (7991, None),
    (CASE_ID, 2),
    (CASE_ID, None),
    (7104, None),
    (CASE_ID, 3),
    (7350, None),
    (7421, 0),
    (CASE_ID, 4),
    (7991, 0),
    (7104, 0),
]
FIRST_HOST = 21


def _checksum16(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    value = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while value >> 16:
        value = (value & 0xFFFF) + (value >> 16)
    return (~value) & 0xFFFF


def _ipv4_frame(
    payload: bytes,
    *,
    source: bytes,
    ident: int,
    fragment_offset: int = 0,
    more_fragments: bool = False,
) -> bytes:
    flags_offset = (0x2000 if more_fragments else 0) | (fragment_offset // 8)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        20 + len(payload),
        ident,
        flags_offset,
        64,
        17,
        0,
        source,
        DESK,
    )
    header = header[:10] + struct.pack("!H", _checksum16(header)) + header[12:]
    ethernet = (
        b"\x02\x00\x00\x00\x00\x50\x02\x00\x00\x00\x00" + source[3:] + b"\x08\x00"
    )
    return ethernet + header + payload


def _udp_datagram(payload: bytes, source_port: int, destination_port: int) -> bytes:
    return (
        struct.pack("!HHHH", source_port, destination_port, len(payload) + 8, 0)
        + payload
    )


def _write_pcap(path: Path, frames: list[tuple[int, int, bytes]]) -> None:
    with path.open("wb") as handle:
        handle.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for seconds, micros, frame in frames:
            handle.write(struct.pack("<IIII", seconds, micros, len(frame), len(frame)))
            handle.write(frame)


def stair_record(
    case_id: int,
    zone: str,
    desk_start_ms: int,
    duration_ms: int,
    command: str,
    receipt: str,
) -> bytes:
    body = (
        f"STAIR1|case_id={case_id}|desk_start_ms={desk_start_ms}|"
        f"duration_ms={duration_ms}|zone={zone}|"
        f"command={command}|receipt={receipt}"
    ).encode("ascii")
    return body + b"|crc32=" + f"{zlib.crc32(body):08x}".encode("ascii")


LOOKALIKES = dict(zip("5S7T3E4A1I0O", "S5T7E3A4I1O0"))
MAX_COPIES = 5


def damage(receipt: str, copy: int = 0) -> str:
    """Swap two characters inside the braces for look-alikes.

    The result reads as naturally as the original, so a damaged copy cannot
    be spotted by eye. Each copy number swaps a different pair.
    """
    chars = list(receipt)
    inner = range(receipt.index("{") + 1, receipt.rindex("}"))
    swappable = [index for index in inner if chars[index] in LOOKALIKES]
    pairs = list(itertools.combinations(swappable, 2))
    if len(pairs) < MAX_COPIES:
        raise ValueError("flag needs more of " + "".join(LOOKALIKES))
    # Start a little way in so the first copy does not touch the first pair.
    step = len(pairs) // MAX_COPIES
    for index in pairs[step // 2 + copy * step]:
        chars[index] = LOOKALIKES[chars[index]]
    return "".join(chars)


def _damaged_copy(record: bytes, receipt: str, copy: int) -> bytes:
    """The record with a damaged receipt and the CRC-32 it was sent with."""
    damaged = record.replace(
        receipt.encode("ascii"), damage(receipt, copy).encode("ascii")
    )
    assert damaged != record and len(damaged) == len(record)
    return damaged


def _arrival_order(count: int) -> list[int]:
    stride = next(step for step in (7, 5, 3, 11, 13) if math.gcd(step, count) == 1)
    return [(3 + slot * stride) % count for slot in range(count)]


def _fragment_frames(
    record: bytes, *, host: int, source_port: int, second: int, phase_us: int
) -> list[tuple[int, int, bytes]]:
    datagram = _udp_datagram(record, source_port, 44101)
    offsets = list(range(0, len(datagram), FRAGMENT_BYTES))
    frames = []
    for slot, index in enumerate(_arrival_order(len(offsets))):
        offset = offsets[index]
        micros = slot * SLOT_US + phase_us
        assert micros < 1_000_000
        frames.append(
            (
                second,
                micros,
                _ipv4_frame(
                    datagram[offset : offset + FRAGMENT_BYTES],
                    source=bytes((10, 26, 3, host)),
                    ident=STAIR_ID,
                    fragment_offset=offset,
                    more_fragments=offset + FRAGMENT_BYTES < len(datagram),
                ),
            )
        )
    return frames


def generate_stairs(dist: Path, flag: str) -> None:
    incidents = {
        CASE_ID: ("lobby-east", DESK_START_MS, DURATION_MS, flag),
        **OTHER_INCIDENTS,
    }
    frames: list[tuple[int, int, bytes]] = []
    for position, (case_id, copy) in enumerate(SENDERS):
        zone, desk_start_ms, duration_ms, receipt = incidents[case_id]
        record = stair_record(
            case_id, zone, desk_start_ms, duration_ms, "BLACKOUT_TEST", receipt
        )
        if copy is not None:
            # Every field still matches the incident, so only the CRC-32
            # tells a damaged copy from the record as sent.
            record = _damaged_copy(record, receipt, copy)
        frames += _fragment_frames(
            record,
            host=FIRST_HOST + position,
            source_port=44100 + case_id % 100,
            second=desk_start_ms // 1000,
            phase_us=position * 1_000,
        )
    # The one receipt a strings scan shows in full never crossed the tunnel in
    # pieces, and it acknowledges a different command.
    readiness = stair_record(
        CASE_ID,
        "lobby-east",
        DESK_START_MS,
        DURATION_MS,
        "READINESS_CHECK",
        READINESS_RECEIPT,
    )
    frames.append(
        (
            DESK_START_MS // 1000,
            175_500,
            _ipv4_frame(
                _udp_datagram(readiness, 44147, 44101),
                source=bytes((10, 26, 3, 47)),
                ident=STAIR_ID,
            ),
        )
    )
    for index in range(6):
        probe = f"tunnel-health|probe={index}|state=normal".encode("ascii")
        frames.append(
            (
                DESK_START_MS // 1000 - 1 + index // 3,
                205_500 + index * 20_000,
                _ipv4_frame(
                    _udp_datagram(probe, 5000, 5001),
                    source=GATEWAY,
                    ident=0xA100 + index,
                ),
            )
        )
    assert len({(seconds, micros) for seconds, micros, _ in frames}) == len(frames)
    frames.sort(key=lambda frame: (frame[0], frame[1]))
    _write_pcap(dist / "stairs.pcap", frames)
