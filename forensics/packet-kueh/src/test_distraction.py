"""Only the CRC and the order-link rule recover the genuine chain."""

import base64
import unittest
import zlib
from pathlib import Path

from _offline_engine import _ipv4_fields, _read_pcap, solve_packet_kueh

DIST = Path(__file__).resolve().parents[1] / "distrib"


def _wrappers():
    for frame in _read_pcap(DIST / "packet_kueh.pcap"):
        _, _, _, protocol, payload = _ipv4_fields(frame)
        if protocol != 17 or not payload[8:].startswith(b"PKUEH|"):
            continue
        prefix, checksum = payload[8:].rsplit(b"|", 1)
        valid = f"{zlib.crc32(prefix) & 0xFFFFFFFF:08x}".encode() == checksum
        _, record_id, next_id, piece = prefix.split(b"|", 3)
        yield int(record_id), int(next_id), piece, valid


def _walk(records):
    pieces, current = [], 0
    while current != 255:
        current, piece = records[current]
        pieces.append(piece)
    return base64.b64decode(b"".join(pieces))


class PacketDistractionTests(unittest.TestCase):
    def test_training_wrapper_is_valid_but_disconnected(self):
        records = {r: n for r, n, _, valid in _wrappers() if valid}
        self.assertEqual(len(records), 8)
        self.assertEqual(records[20], 255)
        walked = []
        current = 0
        while current != 255:
            walked.append(current)
            current = records[current]
        self.assertEqual(walked, [0, 4, 1, 6, 2, 5, 3])
        self.assertNotIn(20, walked)

    def test_crc_is_required(self):
        wrappers = list(_wrappers())
        ids = [r for r, _, _, _ in wrappers]
        for record_id in range(7):
            self.assertEqual(ids.count(record_id), 2)
        flag = solve_packet_kueh(DIST).encode()
        first, last = {}, {}
        for record_id, next_id, piece, _ in wrappers:
            first.setdefault(record_id, (next_id, piece))
            last[record_id] = (next_id, piece)
        self.assertNotEqual(_walk(first), flag)
        self.assertNotEqual(_walk(last), flag)
        self.assertTrue(flag.startswith(b"CYBLTZ2026{"))


if __name__ == "__main__":
    unittest.main()
