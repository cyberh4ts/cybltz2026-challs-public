"""The handout regenerates exactly, and only the reconciled incident gives the flag."""

import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _offline_engine import (
    DECOYS,
    INCIDENTS,
    OFFSET_MS,
    SENSOR_ROWS,
    TARGET,
    generate_94_seconds,
)

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
sys.path.insert(0, str(ROOT / "sol"))
import solve  # noqa: E402

CHALLENGE_YML = (ROOT / "challenge.yml").read_text(encoding="utf-8")
FLAG = re.search(r"content: '(CYBLTZ2026\{[^}]*\})'", CHALLENGE_YML).group(1)

GENERATED = ("lobby_events.sqlite", "sensor_window.csv")
# The post-it photo is a static asset the generator does not produce.
PHOTO = "incident_report.jpg"
HANDOUT = tuple(sorted((*GENERATED, PHOTO)))


def query(sql: str, *params) -> list[tuple]:
    conn = sqlite3.connect(f"file:{DIST / 'lobby_events.sqlite'}?mode=ro", uri=True)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


class NinetyFourSecondsTests(unittest.TestCase):
    def setUp(self):
        self.windows = dict(solve.outage_windows(DIST / "sensor_window.csv"))
        self.zone = "lobby-east"
        self.loss = self.windows[self.zone]

    def test_generator_reproduces_handout(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate_94_seconds(Path(tmp))
            self.assertEqual(
                sorted(path.name for path in Path(tmp).iterdir()), list(GENERATED)
            )
            for name in GENERATED:
                self.assertEqual(
                    (Path(tmp) / name).read_bytes(),
                    (DIST / name).read_bytes(),
                    f"{name} is not byte-identical",
                )

    def test_handout_matches_challenge_yml(self):
        listed = [
            line.strip()[len("- distrib/") :]
            for line in CHALLENGE_YML.splitlines()
            if line.strip().startswith("- distrib/")
        ]
        self.assertEqual(sorted(listed), list(HANDOUT))
        self.assertEqual(sorted(path.name for path in DIST.iterdir()), list(HANDOUT))

    def test_notes_are_only_on_the_photo(self):
        # The offset is on the post-it photo, not in the database, the sensor
        # log or the description.
        tables = query("SELECT name FROM sqlite_master WHERE type = 'table'")
        self.assertEqual(tables, [("incidents",)])
        self.assertEqual(solve.OFFSET_MS, OFFSET_MS)
        self.assertNotIn(str(OFFSET_MS), CHALLENGE_YML.replace(",", ""))

    def test_photo_carries_no_metadata(self):
        # A bare JPEG: no EXIF/XMP/IPTC/ICC/comment segments for players to
        # chase, and nothing from whoever took the picture.
        data = (DIST / PHOTO).read_bytes()
        self.assertEqual(data[:2], b"\xff\xd8")
        offset = 2
        markers = []
        while data[offset] == 0xFF and data[offset + 1] != 0xDA:
            markers.append(data[offset + 1])
            offset += 2 + int.from_bytes(data[offset + 2 : offset + 4], "big")
        metadata = [m for m in markers if 0xE0 <= m <= 0xEF or m == 0xFE]
        self.assertEqual(metadata, [], [hex(m) for m in metadata])

    def test_handout_uses_lf_line_endings(self):
        self.assertNotIn(b"\r", (DIST / "sensor_window.csv").read_bytes())

    def test_solver_recovers_flag(self):
        out = subprocess.check_output(
            [sys.executable, str(ROOT / "sol" / "solve.py")], text=True
        )
        self.assertEqual(out.strip(), FLAG)

    def test_flag_is_the_target_reference(self):
        self.assertEqual(FLAG, "CYBLTZ2026{d47e29ac836f10b2}")
        self.assertEqual(FLAG, f"CYBLTZ2026{{{TARGET[5]}}}")
        refs = [row[5] for row in INCIDENTS]
        self.assertEqual(len(set(refs)), len(refs))
        self.assertTrue(all(re.fullmatch("[0-9a-f]{16}", ref) for ref in refs))

    def test_flag_format_is_not_in_the_handout(self):
        for name in HANDOUT:
            self.assertNotIn(b"CYBLTZ2026", (DIST / name).read_bytes(), name)

    def test_sensor_log_outages(self):
        self.assertGreaterEqual(len(SENSOR_ROWS), 50)
        durations = {}
        for stamp, zone, event in SENSOR_ROWS:
            if event.startswith("lux-"):
                durations.setdefault(zone, {})[event] = stamp
        durations = {
            zone: pair["lux-restored"] - pair["lux-loss"]
            for zone, pair in durations.items()
        }
        self.assertEqual(len(durations), 7)
        # Two zones were dark for exactly 94 s; the rest are near misses.
        self.assertEqual(sorted(self.windows), ["lobby-east", "lobby-west"])
        self.assertEqual(durations["atrium"], 93000)
        self.assertEqual(durations["mezzanine"], 94500)

    def test_only_one_outage_has_an_incident(self):
        sql = (
            "SELECT id FROM incidents "
            "WHERE zone = ? AND start_ms = ? AND duration_ms = 94000"
        )
        west = self.windows["lobby-west"]
        self.assertEqual(query(sql, "lobby-west", west - OFFSET_MS), [])
        # The lobby-west incident in the same second is one second off.
        self.assertEqual(query(sql, "lobby-west", west - OFFSET_MS - 1000), [(7421,)])

    def test_clock_correction_selects_the_incident(self):
        self.assertEqual(query("SELECT count(*) FROM incidents"), [(400,)])
        # Zone and duration alone leave dozens of candidates, and so does
        # adding the post-it's severity or the day of the drill.
        candidates = query(
            "SELECT id FROM incidents WHERE zone = ? AND duration_ms = 94000",
            self.zone,
        )
        self.assertGreater(len(candidates), 15)
        sev5 = query(
            "SELECT id FROM incidents "
            "WHERE zone = ? AND duration_ms = 94000 AND severity = 5",
            self.zone,
        )
        self.assertGreater(len(sev5), 5)
        start_sql = (
            "SELECT id FROM incidents "
            "WHERE zone = ? AND start_ms = ? AND duration_ms = 94000"
        )
        self.assertEqual(query(start_sql, self.zone, self.loss - OFFSET_MS), [(7319,)])
        # Every way of getting the last step wrong finds a real-looking
        # incident with its own reference.
        west = self.windows["lobby-west"]
        mistakes = {
            "uncorrected": (self.zone, self.loss),
            "offset added": (self.zone, self.loss + OFFSET_MS),
            "offset as 17 s": (self.zone, self.loss - 17000),
            "offset as 18 s": (self.zone, self.loss - 18000),
            "lobby-west time": (self.zone, west - OFFSET_MS),
            "lobby-west uncorrected": ("lobby-west", west),
            "lobby-west offset added": ("lobby-west", west + OFFSET_MS),
        }
        self.assertEqual(sorted(mistakes), sorted(DECOYS))
        for mistake, (zone, start_ms) in mistakes.items():
            self.assertEqual(
                query(start_sql, zone, start_ms), [(DECOYS[mistake][0],)], mistake
            )

    def test_post_it_filters_leave_many_candidates(self):
        # Zone, duration, the drill's severity and its weekday do not get a
        # guesser below the decoys: a handful of submissions is not enough.
        rows = query(
            "SELECT id FROM incidents WHERE zone IN ('lobby-east', 'lobby-west') "
            "AND duration_ms = 94000 AND severity = 5 "
            "AND strftime('%w', start_ms / 1000, 'unixepoch') = '3'"
        )
        self.assertGreaterEqual(len(rows), 9)
        self.assertIn((7319,), rows)


if __name__ == "__main__":
    unittest.main()
