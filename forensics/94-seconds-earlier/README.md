# 94 Seconds Earlier

A timeline-correlation challenge across two clocks. The controller's sensor log holds 59 events from eight zones; two zones were dark for exactly 94 seconds, one second apart, and others are near misses (93, 94.5 seconds). The security desk's SQLite database records 400 incidents on a clock that runs 17,342 ms behind. A photo of the security desk's post-its (`incident_report.jpg`) states that offset. Subtracting the offset from the controller's lux-loss time picks out exactly one incident, and the flag is its `incident_ref` wrapped as `CYBLTZ2026{<incident_ref>}`.

## Challenge Description

Category: Forensics

The lobby controller and security desk logged the same 94-second outage with disagreeing clocks. Reconcile the incident and submit its incident reference as `CYBLTZ2026{<incident_ref>}`.

## Files

- `distrib/incident_report.jpg`: photo of the security desk's post-its (clock offset, drill note)
- `distrib/sensor_window.csv`: 59 controller light, door and occupancy events (controller clock)
- `distrib/lobby_events.sqlite`: security desk incident table, 400 rows (desk clock)

The handout has nothing to check an answer against offline, so a guess costs a submission, and CTFd's submission rate limiting is what slows down brute force. The database is deliberately busy so that guessing doesn't pay off. Zone, duration, the drill's severity and its weekday together still leave nine incidents in the two 94-second zones, all within 37 seconds of each other. Each of the eight wrong ones is what a specific mistake finds:

| Incident | Zone       | Mistake                                    |
| -------- | ---------- | ------------------------------------------ |
| 7326     | lobby-east | raw controller time, no correction         |
| 7333     | lobby-east | offset added instead of subtracted         |
| 7312     | lobby-east | offset truncated to 17 s                   |
| 7324     | lobby-east | offset rounded to 18 s                     |
| 7337     | lobby-east | lobby-west's corrected time                |
| 7415     | lobby-west | raw controller time, no correction         |
| 7428     | lobby-west | offset added instead of subtracted         |
| 7421     | lobby-west | one second off lobby-west's corrected time |

Five incidents (7104, 7319, 7350, 7421, 7991) are reused by The Packet That Took the Stairs and must not change without it.

No live service is required. The description deliberately gives only the scenario and the flag format: the clock offset is on the post-it photo, for players to find when they look through the handout.

## Flag Configuration

The flag is the `incident_ref` of incident 7319, `CYBLTZ2026{d47e29ac836f10b2}`, set case-insensitive in `challenge.yml`. To change it, change that incident's reference in `src/_offline_engine.py` (The Packet That Took the Stairs only uses its ID, start and duration), regenerate the handout, and update `challenge.yml` to match:

```sh
python src/generate.py
python sol/solve.py
```

The generator writes the database and the sensor log; `incident_report.jpg` is a static photo (metadata stripped) and must be retaken if the offset ever changes. Generation is deterministic and needs only the Python standard library; the SQLite header's library-version stamp is pinned so the database is byte-identical across SQLite versions. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- Convert the controller lux-loss timestamp to desk time before filtering SQLite incidents by zone, start and duration.
- The controller is ahead of the desk, so subtract the full millisecond offset. Several incidents sit within seconds of the right one, each with its own reference.

## Author

Anonymous
