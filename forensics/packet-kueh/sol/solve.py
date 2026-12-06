"""Packet Kueh solver: keep CRC-valid wrappers, walk the chain from ID 0, decode."""

import argparse
import base64
import struct
import zlib
from pathlib import Path

DEFAULT_PCAP = Path(__file__).resolve().parents[1] / "distrib" / "packet_kueh.pcap"


def udp_payloads(path):
    """Yield UDP payloads from a classic little-endian Ethernet/IPv4 PCAP."""
    blob = path.read_bytes()
    offset = 24  # skip the global header
    while offset + 16 <= len(blob):
        _, _, length, _ = struct.unpack_from("<IIII", blob, offset)
        frame = blob[offset + 16 : offset + 16 + length]
        offset += 16 + length
        if frame[12:14] != b"\x08\x00":  # not IPv4
            continue
        ip = frame[14:]
        if ip[9] != 17:  # not UDP
            continue
        ihl = (ip[0] & 0x0F) * 4
        total = struct.unpack_from("!H", ip, 2)[0]
        yield ip[ihl + 8 : total]


def solve(path):
    records = {}
    for payload in udp_payloads(path):
        if not payload.startswith(b"PKUEH|"):
            continue
        prefix, crc = payload.rsplit(b"|", 1)
        if b"%08x" % zlib.crc32(prefix) != crc:
            continue  # look-alike with a broken checksum
        _, record_id, next_id, piece = prefix.split(b"|")
        records[int(record_id)] = (int(next_id), piece)

    pieces = []
    record_id = 0
    while record_id != 255:
        record_id, piece = records[record_id]
        pieces.append(piece)
    return base64.b64decode(b"".join(pieces)).decode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pcap", nargs="?", type=Path, default=DEFAULT_PCAP)
    print(solve(parser.parse_args().pcap))


if __name__ == "__main__":
    main()
