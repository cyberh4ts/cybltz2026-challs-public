"""Generator for the 94 Seconds Earlier handout."""

from __future__ import annotations

import hashlib
import sqlite3
import struct
from pathlib import Path

# The controller clock runs this far ahead of the security desk.
OFFSET_MS = 17342
DESK_START_MS = 1782902525000
DURATION_MS = 94000

# id, zone, start_ms (desk clock), duration_ms, severity, incident_ref
# These five also appear in The Packet That Took the Stairs; keep them as is.
CORE_INCIDENTS = [
    (7104, "atrium", 1782902400123, 94000, 2, "6f824b19a0e7d3c5"),
    (7319, "lobby-east", DESK_START_MS, DURATION_MS, 5, "d47e29ac836f10b2"),
    (7350, "lobby-east", DESK_START_MS, 87000, 5, "bc912e4f0d753a68"),
    (7421, "lobby-west", DESK_START_MS, DURATION_MS, 5, "32aa08f17dc64e9b"),
    (7991, "lobby-east", 1782816125000, DURATION_MS, 5, "e812c3479a60bd5f"),
]
TARGET = CORE_INCIDENTS[1]

# The flag is the target's reference and there is nothing to check a guess
# against offline, so every wrong turn at the last step lands on its own
# Wednesday sev-5 94-second incident and costs a submission. Keyed by mistake.
EAST_LOSS_MS = DESK_START_MS + OFFSET_MS  # lobby-east loss, controller clock
WEST_LOSS_MS = EAST_LOSS_MS + 1000  # lobby-west loss, controller clock
DECOYS = {
    "uncorrected": (7326, "lobby-east", EAST_LOSS_MS, "9c05e1b7343fa62d"),
    "offset added": (7333, "lobby-east", EAST_LOSS_MS + OFFSET_MS, "41d8f0736ab29ce5"),
    "offset as 17 s": (7312, "lobby-east", EAST_LOSS_MS - 17000, "7c34d22cf01194f2"),
    "offset as 18 s": (7324, "lobby-east", EAST_LOSS_MS - 18000, "5bf0590e5544593d"),
    "lobby-west time": (
        7337,
        "lobby-east",
        WEST_LOSS_MS - OFFSET_MS,
        "15292f9618289c36",
    ),
    "lobby-west uncorrected": (7415, "lobby-west", WEST_LOSS_MS, "ddb44079774e60ae"),
    "lobby-west offset added": (
        7428,
        "lobby-west",
        WEST_LOSS_MS + OFFSET_MS,
        "275ec9f050773e73",
    ),
}
DECOY_INCIDENTS = [
    (incident_id, zone, start_ms, DURATION_MS, 5, ref)
    for incident_id, zone, start_ms, ref in DECOYS.values()
]

ZONES = (
    "lobby-east",
    "lobby-west",
    "atrium",
    "mezzanine",
    "loading-dock",
    "carpark-b1",
    "server-room",
    "roof-plant",
)
FILLER_INCIDENTS = 400 - len(CORE_INCIDENTS) - len(DECOY_INCIDENTS)
FILLER_DURATIONS = (94000, 94000, 94000, 87000, 93000, 95000, 60000, 120000)
WEEK_MS = 7 * 86_400_000

# The offset is not in the generated files. It is on distrib/incident_report.jpg,
# a photo of the security desk's post-its:
#   "Lobby controller clock is FAST. 17342 ms ahead of our desk DB."
#   "Outage drill Wed: log it as sev 5"
# The photo is a static asset: if any of these values change, retake it.

# Light losses on the controller clock: zone, start relative to the lobby-east
# loss, duration. Only lobby-east and lobby-west were dark for exactly 94 s,
# and lobby-west started a second later, which no desk incident matches.
CONTROLLER_START_MS = EAST_LOSS_MS
OUTAGES = [
    ("roof-plant", -61000, 60000),
    ("mezzanine", -3000, 94500),
    ("lobby-east", 0, DURATION_MS),
    ("carpark-b1", 500, 87000),
    ("lobby-west", 1000, DURATION_MS),
    ("atrium", 2000, 93000),
    ("loading-dock", 4000, 120000),
]
PING_EVENTS = ("occupancy-ping", "door-open", "door-closed")
PINGS = 45

# SQLite stamps the writing library's version into the database header
# (offset 96). Pin it so the handout is byte-identical whichever SQLite
# version the generator runs on; readers ignore the field.
SQLITE_VERSION_STAMP = 3049001


def _draw(label: str, modulus: int) -> int:
    """A fixed pseudo-random number, the same on every Python version."""
    digest = hashlib.sha256(f"94-seconds|{label}".encode("ascii")).digest()
    return int.from_bytes(digest[:8], "big") % modulus


def _filler_incidents() -> list[tuple]:
    taken = {row[0] for row in (*CORE_INCIDENTS, *DECOY_INCIDENTS)}
    rows = []
    index = 0
    while len(rows) < FILLER_INCIDENTS:
        incident_id = 7001 + (index * 5) // 2
        index += 1
        if incident_id in taken:
            continue
        start_ms = DESK_START_MS - WEEK_MS + _draw(f"start|{incident_id}", 2 * WEEK_MS)
        if _draw(f"round|{incident_id}", 2):
            start_ms -= start_ms % 1000
        rows.append(
            (
                incident_id,
                ZONES[_draw(f"zone|{incident_id}", len(ZONES))],
                start_ms,
                FILLER_DURATIONS[
                    _draw(f"duration|{incident_id}", len(FILLER_DURATIONS))
                ],
                1 + _draw(f"severity|{incident_id}", 5),
                hashlib.sha256(
                    f"94-seconds|nonce|{incident_id}".encode("ascii")
                ).hexdigest()[:16],
            )
        )
    return rows


INCIDENTS = sorted([*CORE_INCIDENTS, *DECOY_INCIDENTS, *_filler_incidents()])
assert len({row[0] for row in INCIDENTS}) == len(INCIDENTS) == 400
assert [row for row in INCIDENTS if row[1:4] == TARGET[1:4]] == [TARGET]


def _sensor_rows() -> list[tuple[int, str, str]]:
    rows = []
    for zone, start, duration in OUTAGES:
        rows.append((CONTROLLER_START_MS + start, zone, "lux-loss"))
        rows.append((CONTROLLER_START_MS + start + duration, zone, "lux-restored"))
    for index in range(PINGS):
        rows.append(
            (
                CONTROLLER_START_MS - 90000 + _draw(f"ping-time|{index}", 300000),
                ZONES[_draw(f"ping-zone|{index}", len(ZONES))],
                PING_EVENTS[_draw(f"ping-event|{index}", len(PING_EVENTS))],
            )
        )
    return sorted(rows)


SENSOR_ROWS = _sensor_rows()


def generate_94_seconds(dist: Path) -> None:
    db_path = dist / "lobby_events.sqlite"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE incidents(id INTEGER PRIMARY KEY, zone TEXT, start_ms INTEGER, duration_ms INTEGER, severity INTEGER, incident_ref TEXT)"
    )
    conn.executemany("INSERT INTO incidents VALUES(?,?,?,?,?,?)", INCIDENTS)
    conn.commit()
    conn.close()
    with db_path.open("r+b") as handle:
        handle.seek(96)
        handle.write(struct.pack(">I", SQLITE_VERSION_STAMP))

    lines = ["controller_ms,zone,event"]
    lines += [f"{stamp},{zone},{event}" for stamp, zone, event in SENSOR_ROWS]
    (dist / "sensor_window.csv").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
