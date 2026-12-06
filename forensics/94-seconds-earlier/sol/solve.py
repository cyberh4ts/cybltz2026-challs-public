"""Reconcile the controller and desk clocks and print the incident's reference.

The clock offset comes from the post-its in incident_report.jpg; everything
else is read from the other handout files.
"""

import argparse
import csv
import sqlite3
from pathlib import Path

DEFAULT_DIST = Path(__file__).resolve().parents[1] / "distrib"

OFFSET_MS = 17342  # post-it: "17342 ms ahead of our desk DB"
OUTAGE_MS = 94 * 1000


def outage_windows(sensor_csv: Path) -> list[tuple[str, int]]:
    """Return (zone, loss) for every zone that was dark for exactly 94 s."""
    events = {}
    with sensor_csv.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            events[(row["zone"], row["event"])] = int(row["controller_ms"])
    return [
        (zone, loss)
        for (zone, event), loss in events.items()
        if event == "lux-loss" and events[(zone, "lux-restored")] - loss == OUTAGE_MS
    ]


def solve(dist: Path) -> str:
    conn = sqlite3.connect(dist / "lobby_events.sqlite")
    rows = []
    for zone, loss in outage_windows(dist / "sensor_window.csv"):
        # The controller is ahead, so the same instant reads earlier on the
        # desk. More than one zone was dark for 94 s; only one has an incident.
        rows += conn.execute(
            "SELECT id, incident_ref FROM incidents "
            "WHERE zone = ? AND start_ms = ? AND duration_ms = ?",
            (zone, loss - OFFSET_MS, OUTAGE_MS),
        ).fetchall()
    conn.close()
    if len(rows) != 1:
        raise ValueError(f"expected one matching incident, found {len(rows)}")
    _, ref = rows[0]
    return f"CYBLTZ2026{{{ref}}}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", nargs="?", type=Path, default=DEFAULT_DIST)
    args = parser.parse_args()
    print(solve(args.dist))


if __name__ == "__main__":
    main()
