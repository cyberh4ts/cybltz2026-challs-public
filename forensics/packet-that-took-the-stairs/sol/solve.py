"""Reassemble the fragmented STAIR1 records in stairs.pcap and pick the receipt.

The incident values come from 94 Seconds Earlier; everything else is read
from the capture.
"""

import argparse
import struct
import zlib
from pathlib import Path

DEFAULT_PCAP = Path(__file__).resolve().parents[1] / "distrib" / "stairs.pcap"

# Part 1: incident 7319 started at this security-desk time and ran 94 seconds.
CASE_ID = 7319
DESK_START_MS = 1782902525000
DURATION_MS = 94000


def ipv4_packets(pcap: Path):
    """Yield (source, destination, protocol, id, offset, more, payload)."""
    blob = pcap.read_bytes()
    if blob[:4] != b"\xd4\xc3\xb2\xa1":
        raise ValueError("expected a little-endian microsecond PCAP")
    position = 24
    while position < len(blob):
        captured = struct.unpack_from("<I", blob, position + 8)[0]
        frame = blob[position + 16 : position + 16 + captured]
        position += 16 + captured
        if frame[12:14] != b"\x08\x00":
            continue
        ip = frame[14:]
        header_len = (ip[0] & 0x0F) * 4
        total_len, ident, flags_offset = struct.unpack_from("!HHH", ip, 2)
        yield (
            ip[12:16],
            ip[16:20],
            ip[9],
            ident,
            (flags_offset & 0x1FFF) * 8,  # the header counts in 8-byte units
            bool(flags_offset & 0x2000),
            ip[header_len:total_len],
        )


def fragment_groups(pcap: Path) -> dict[tuple, list[tuple[int, bool, bytes]]]:
    """Collect fragments per datagram: source, destination, protocol and ID."""
    groups = {}
    for source, destination, protocol, ident, offset, more, payload in ipv4_packets(
        pcap
    ):
        if offset or more:
            key = (source, destination, protocol, ident)
            groups.setdefault(key, []).append((offset, more, payload))
    return groups


def reassemble(fragments: list[tuple[int, bool, bytes]]) -> bytes:
    """Place every fragment at its offset and insist on exact coverage."""
    ends = [offset + len(payload) for offset, more, payload in fragments if not more]
    if len(ends) != 1:
        raise ValueError("expected exactly one final fragment")
    datagram = bytearray(ends[0])
    covered = bytearray(ends[0])
    for offset, _, payload in fragments:
        end = offset + len(payload)
        if end > len(datagram) or any(covered[offset:end]):
            raise ValueError("overlapping or overlong fragment")
        datagram[offset:end] = payload
        covered[offset:end] = b"\x01" * len(payload)
    if not all(covered):
        raise ValueError("gap between fragments")
    return bytes(datagram)


def parse_record(datagram: bytes) -> tuple[dict[str, str], bool]:
    """Return the STAIR1 fields and whether the trailing CRC-32 matches."""
    body, _, crc_hex = datagram[8:].rpartition(b"|crc32=")  # skip the UDP header
    fields = dict(part.split("=", 1) for part in body.decode("ascii").split("|")[1:])
    return fields, zlib.crc32(body) == int(crc_hex, 16)


def solve(pcap: Path) -> str:
    receipts = []
    for fragments in fragment_groups(pcap).values():
        fields, crc_ok = parse_record(reassemble(fragments))
        if (
            fields["case_id"] == str(CASE_ID)
            and fields["desk_start_ms"] == str(DESK_START_MS)
            and fields["duration_ms"] == str(DURATION_MS)
            and crc_ok
        ):
            receipts.append(fields["receipt"])
    if len(receipts) != 1:
        raise ValueError(f"expected one intact matching record, found {len(receipts)}")
    return receipts[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pcap", nargs="?", type=Path, default=DEFAULT_PCAP)
    args = parser.parse_args()
    print(solve(args.pcap))


if __name__ == "__main__":
    main()
