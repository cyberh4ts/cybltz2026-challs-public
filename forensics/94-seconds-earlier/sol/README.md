# 94 Seconds Earlier Writeup

## Overview

Two systems logged the same lobby blackout, each on its own clock. The
controller's sensor log tells us when the lights went out; the security desk's
database holds the incident record we need, but its timestamps are on a clock
that runs behind the controller's. A photo of the post-its stuck to the
security desk's monitor gives the clock offset. Once the controller time is
converted to desk time, exactly one incident matches, and its reference is
the flag.

## The handout

```
$ file incident_report.jpg lobby_events.sqlite sensor_window.csv
incident_report.jpg: JPEG image data, progressive, precision 8, 1024x687, components 3
lobby_events.sqlite: SQLite 3.x database, last written using SQLite version 3049001, file counter 2, database pages 7, cookie 0x1, schema 4, UTF-8, version-valid-for 2
sensor_window.csv:   CSV ASCII text
```

The description only sets the scene and says the flag is the incident's
reference, so everything else has to come out of the CSV, the database and the
post-its. Nothing in the handout confirms an answer, so it pays to be sure
before submitting.

## Step 1 - Find the outage in the sensor log

`sensor_window.csv` has 59 events from eight zones: door and occupancy pings,
and light losses. Only the `lux-` events matter here:

```
$ grep lux- sensor_window.csv
1782902481342,roof-plant,lux-loss
1782902539342,mezzanine,lux-loss
1782902541342,roof-plant,lux-restored
1782902542342,lobby-east,lux-loss
1782902542842,carpark-b1,lux-loss
1782902543342,lobby-west,lux-loss
1782902544342,atrium,lux-loss
1782902546342,loading-dock,lux-loss
1782902629842,carpark-b1,lux-restored
1782902633842,mezzanine,lux-restored
1782902636342,lobby-east,lux-restored
1782902637342,atrium,lux-restored
1782902637342,lobby-west,lux-restored
1782902666342,loading-dock,lux-restored
```

Seven zones lost light around the same time. The challenge is about a
94-second outage, so pair each loss with its restore:

| Zone         | Loss          | Restored      | Dark for  |
| ------------ | ------------- | ------------- | --------- |
| roof-plant   | 1782902481342 | 1782902541342 | 60000 ms  |
| mezzanine    | 1782902539342 | 1782902633842 | 94500 ms  |
| lobby-east   | 1782902542342 | 1782902636342 | 94000 ms  |
| carpark-b1   | 1782902542842 | 1782902629842 | 87000 ms  |
| lobby-west   | 1782902543342 | 1782902637342 | 94000 ms  |
| atrium       | 1782902544342 | 1782902637342 | 93000 ms  |
| loading-dock | 1782902546342 | 1782902666342 | 120000 ms |

Two zones were dark for exactly 94 000 ms: `lobby-east` from `1782902542342`
and `lobby-west` from `1782902543342`, one second apart. The mezzanine and the
atrium are near misses. Both candidates go forward to the database.

## Step 2 - Read the post-its and the database

`incident_report.jpg` is a photo of the post-its on the security desk's
monitor, and they are the missing manual:

![Post-its under a monitor: the clock offset and a drill reminder](../distrib/incident_report.jpg)

```text
Lobby controller clock is FAST.
17342 ms ahead of our desk DB.
Facilities told. Still not fixed.
```

```text
Outage drill Wed: log it as sev 5
```

So the two clocks differ by 17 342 ms. The other note says the outage
was a drill on a Wednesday, logged at severity 5. The database has a single
table:

```
$ sqlite3 lobby_events.sqlite .tables
incidents
$ sqlite3 lobby_events.sqlite .schema
CREATE TABLE incidents(id INTEGER PRIMARY KEY, zone TEXT, start_ms INTEGER, duration_ms INTEGER, severity INTEGER, incident_ref TEXT);
```

The same thing in DB Browser for SQLite, under Database Structure:

![DB Browser for SQLite listing the single incidents table](evidence/01-database-structure.png)

```
$ sqlite3 lobby_events.sqlite 'SELECT count(*) FROM incidents;'
400
$ sqlite3 -header -column lobby_events.sqlite 'SELECT * FROM incidents LIMIT 5;'
 id       zone        start_ms     duration_ms  severity    incident_ref
----  ------------  -------------  -----------  --------  ----------------
7001  loading-dock  1783380155000       120000         3  ff15427d080618ac
7003  server-room   1783350110000       120000         1  9dadce56f9599e6c
7006  atrium        1782870051000        94000         2  783ab603d33c1d30
7008  lobby-west    1783088363000        94000         4  45aaf7557155e89c
7011  atrium        1783017671000        94000         2  5a76e8c4d82d2f03
```

![The first rows of the 400-row incidents table in the Browse Data tab](evidence/02-incidents-table.png)

Four hundred incidents over two weeks, each with its own reference, so the right
row has to be found rather than guessed.

## Step 3 - Convert to desk time and find the incident

Zone and duration are nowhere near enough, and the drill post-it's severity
only helps a little:

```
$ sqlite3 lobby_events.sqlite "SELECT count(*) FROM incidents WHERE zone = 'lobby-east' AND duration_ms = 94000;"
26
$ sqlite3 lobby_events.sqlite "SELECT count(*) FROM incidents WHERE zone = 'lobby-east' AND duration_ms = 94000 AND severity = 5;"
12
```

Adding the Wednesday from the same post-it, and letting in lobby-west (the
other zone that was dark for 94 seconds), leaves nine incidents, all within
37 seconds of each other:

```
$ sqlite3 -header -column lobby_events.sqlite "SELECT id, zone, start_ms, datetime(start_ms / 1000, 'unixepoch') AS utc FROM incidents WHERE zone IN ('lobby-east', 'lobby-west') AND duration_ms = 94000 AND severity = 5 AND strftime('%w', start_ms / 1000, 'unixepoch') = '3' ORDER BY start_ms;"
 id      zone       start_ms             utc
----  ----------  -------------  -------------------
7324  lobby-east  1782902524342  2026-07-01 10:42:04
7319  lobby-east  1782902525000  2026-07-01 10:42:05
7421  lobby-west  1782902525000  2026-07-01 10:42:05
7312  lobby-east  1782902525342  2026-07-01 10:42:05
7337  lobby-east  1782902526000  2026-07-01 10:42:06
7326  lobby-east  1782902542342  2026-07-01 10:42:22
7415  lobby-west  1782902543342  2026-07-01 10:42:23
7333  lobby-east  1782902559684  2026-07-01 10:42:39
7428  lobby-west  1782902560684  2026-07-01 10:42:40
```

Only the exact start time can separate them, and every one has its own reference.
Searching for the raw controller timestamp does find an incident:

```
$ sqlite3 -header -column lobby_events.sqlite "SELECT * FROM incidents WHERE zone = 'lobby-east' AND start_ms = 1782902542342 AND duration_ms = 94000;"
 id      zone       start_ms     duration_ms  severity    incident_ref
----  ----------  -------------  -----------  --------  ----------------
7326  lobby-east  1782902542342        94000         5  9c05e1b7343fa62d
```

![Execute SQL tab returning incident 7326 for the uncorrected controller time](evidence/03-uncorrected-time.png)

It is the wrong one, and the clock post-it explains why. The sensor log is on
the controller's clock and the database is on the desk's. The controller runs
ahead, so it reads a larger number than the desk for the same instant, and the
desk saw the lights go out at:

```
$ python3 -c 'print(1782902542342 - 17342)'
1782902525000
```

Incident 7333 is what adding the offset instead of subtracting it lands on,
and 7312 and 7324 are what you get by rounding the offset to 17 or 18 seconds.
The duration is unaffected, because a constant offset cancels out when two
controller timestamps are subtracted. The corrected time pins the incident
down:

```
$ sqlite3 -header -column lobby_events.sqlite "SELECT * FROM incidents WHERE zone = 'lobby-east' AND start_ms = 1782902525000 AND duration_ms = 94000;"
 id      zone       start_ms     duration_ms  severity    incident_ref
----  ----------  -------------  -----------  --------  ----------------
7319  lobby-east  1782902525000        94000         5  d47e29ac836f10b2
```

![Execute SQL tab returning only incident 7319 once the offset is subtracted](evidence/04-unique-match.png)

The other 94-second zone drops out here. `lobby-west` went dark at
`1782902543342`, which is `1782902526000` on the desk clock, and no lobby-west
incident matches. Incident 7337 starts at that time, but in lobby-east, and
7421 is a lobby-west incident one second earlier:

```
$ sqlite3 -header -column lobby_events.sqlite "SELECT * FROM incidents WHERE zone = 'lobby-west' AND start_ms = 1782902543342 - 17342 AND duration_ms = 94000;"
```

Incident `7319`, reference `d47e29ac836f10b2`. Wrapped in the flag format from
the description, that is the flag.

## Flag

```
CYBLTZ2026{d47e29ac836f10b2}
```

## Solve script

`solve.py` is standalone and standard-library only. From the challenge
directory:

```sh
$ python sol/solve.py
CYBLTZ2026{d47e29ac836f10b2}
```

It takes an optional handout directory (default `distrib/`), takes every
zone that was dark for exactly 94 seconds, applies the 17,342 ms correction to
each, and fails if the database does not return exactly one incident in total.
