"""The capture regenerates exactly, and only real reassembly finds the receipt."""

import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import (
    CASE_ID,
    DESK_START_MS,
    DURATION_MS,
    FRAGMENT_BYTES,
    READINESS_RECEIPT,
    SENDERS,
    STAIR_ID,
    damage,
    generate_stairs,
)

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
PCAP = DIST / "stairs.pcap"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

CHALLENGE_YML = (ROOT / "challenge.yml").read_text(encoding="utf-8")
FLAG = next(
    line.strip()[2:]
    for line in CHALLENGE_YML.splitlines()
    if line.strip().startswith("- CYBLTZ2026{")
)
RAW = PCAP.read_bytes()


def records() -> dict[bytes, tuple[dict[str, str], bool]]:
    """Reassembled STAIR1 records keyed by source address."""
    return {
        key[0]: solve.parse_record(solve.reassemble(fragments))
        for key, fragments in solve.fragment_groups(PCAP).items()
    }


def matches_part_one(fields: dict[str, str]) -> bool:
    return (
        fields["case_id"] == str(CASE_ID)
        and fields["desk_start_ms"] == str(DESK_START_MS)
        and fields["duration_ms"] == str(DURATION_MS)
    )


class PacketStairsTests(unittest.TestCase):
    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_stairs(Path(tmp), FLAG)
            self.assertEqual(
                [path.name for path in Path(tmp).iterdir()], ["stairs.pcap"]
            )
            self.assertEqual((Path(tmp) / "stairs.pcap").read_bytes(), RAW)

    def test_handout_matches_challenge_yml(self):
        listed = [
            line.strip()[len("- distrib/") :]
            for line in CHALLENGE_YML.splitlines()
            if line.strip().startswith("- distrib/")
        ]
        self.assertEqual(listed, ["stairs.pcap"])
        self.assertEqual([path.name for path in DIST.iterdir()], ["stairs.pcap"])

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_strings_scan_does_not_find_the_flag(self):
        self.assertFalse(FLAG.encode() in RAW)
        # Past the flag prefix, no run longer than one fragment survives.
        for start in range(FLAG.index("{"), len(FLAG) - FRAGMENT_BYTES):
            window = FLAG[start : start + FRAGMENT_BYTES + 1]
            self.assertFalse(window.encode() in RAW, window)
        # The only complete receipt in the raw bytes is the unfragmented bait.
        whole = re.findall(rb"CYBLTZ2026\{[^}|]*\}", RAW)
        self.assertEqual(whole, [READINESS_RECEIPT.encode()])
        self.assertNotEqual(READINESS_RECEIPT, FLAG)

    def test_every_host_shares_one_ip_id(self):
        groups = solve.fragment_groups(PCAP)
        self.assertEqual(len(groups), len(SENDERS))
        self.assertEqual({key[3] for key in groups}, {STAIR_ID})
        for fragments in groups.values():
            offsets = [offset for offset, _, _ in fragments]
            self.assertNotEqual(offsets, sorted(offsets))
            self.assertTrue(all(len(p) <= FRAGMENT_BYTES for _, _, p in fragments))

    def test_grouping_by_id_alone_fails(self):
        merged = [
            fragment
            for fragments in solve.fragment_groups(PCAP).values()
            for fragment in fragments
        ]
        with self.assertRaises(ValueError):
            solve.reassemble(merged)

    def test_receipts_give_nothing_away(self):
        receipts = [fields["receipt"] for fields, _ in records().values()]
        # Fourteen different receipts, all the same length as the flag.
        self.assertEqual(len(set(receipts)), len(SENDERS))
        self.assertEqual(len(SENDERS), 14)
        self.assertEqual({len(receipt) for receipt in receipts}, {len(FLAG)})

    def test_part_one_narrows_to_six_records(self):
        found = records()
        same_second = [
            fields
            for fields, _ in found.values()
            if fields["desk_start_ms"] == str(DESK_START_MS)
        ]
        self.assertEqual(len(same_second), 10)
        matching = [
            (fields, ok) for fields, ok in found.values() if matches_part_one(fields)
        ]
        self.assertEqual(len(matching), 6)
        self.assertEqual(
            {fields["command"] for fields, _ in matching}, {"BLACKOUT_TEST"}
        )
        self.assertEqual({fields["zone"] for fields, _ in matching}, {"lobby-east"})

    def test_only_the_crc_separates_the_matching_records(self):
        matching = [
            (fields["receipt"], ok)
            for fields, ok in records().values()
            if matches_part_one(fields)
        ]
        expected = [(FLAG, True)] + [(damage(FLAG, copy), False) for copy in range(5)]
        self.assertEqual(sorted(matching), sorted(expected))
        self.assertEqual(len({receipt for receipt, _ in expected}), 6)
        # Four other records are intact too, so a CRC check alone finds five.
        others = [
            ok for fields, ok in records().values() if not matches_part_one(fields)
        ]
        self.assertEqual(sorted(others), [False] * 4 + [True] * 4)

    def test_genuine_record_is_neither_first_nor_last(self):
        # Taking the first or the last record that matches Part 1 picks a
        # damaged copy.
        matching = [
            fields["receipt"]
            for fields, _ in records().values()
            if matches_part_one(fields)
        ]
        self.assertNotEqual(matching[0], FLAG)
        self.assertNotEqual(matching[-1], FLAG)
        self.assertIn(FLAG, matching)

    def test_records_agree_with_part_one_desk_table(self):
        desk = ROOT.parent / "94-seconds-earlier" / "distrib" / "lobby_events.sqlite"
        if not desk.exists():
            self.skipTest("94 Seconds Earlier is not checked out next to this one")
        conn = sqlite3.connect(f"file:{desk}?mode=ro", uri=True)
        try:
            rows = {
                row[0]: row[1:]
                for row in conn.execute(
                    "SELECT id, zone, start_ms, duration_ms FROM incidents"
                )
            }
        finally:
            conn.close()
        for fields, _ in records().values():
            self.assertEqual(
                rows[int(fields["case_id"])],
                (
                    fields["zone"],
                    int(fields["desk_start_ms"]),
                    int(fields["duration_ms"]),
                ),
            )


if __name__ == "__main__":
    unittest.main()
