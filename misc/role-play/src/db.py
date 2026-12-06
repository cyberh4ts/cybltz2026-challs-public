"""SQLite storage shared by the chat (app.py) and the staff endpoints (admin.py)."""

import os
import sqlite3
import time

from limits import Bucket, is_forged

# Event kinds for a message the model answered.
ANSWERED = ("reply", "pass", "talked_into")

db = sqlite3.connect(
    os.environ.get("DB_PATH", "/data/ichiko.db"),
    check_same_thread=False,
    isolation_level=None,
)
db.row_factory = sqlite3.Row
db.executescript(
    """
    PRAGMA journal_mode = WAL;
    PRAGMA synchronous = NORMAL;
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY, conv TEXT, team TEXT, role TEXT, content TEXT,
        forged INTEGER DEFAULT 0, ts REAL);
    CREATE INDEX IF NOT EXISTS messages_conv ON messages (conv, id);
    CREATE INDEX IF NOT EXISTS messages_team ON messages (team, conv);
    CREATE TABLE IF NOT EXISTS quota (team TEXT PRIMARY KEY, tokens REAL, updated REAL);
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY, ts REAL, team TEXT, conv TEXT, kind TEXT, detail TEXT,
        cost REAL DEFAULT 0, wait_s REAL DEFAULT 0, latency_s REAL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS events_conv ON events (conv, id);
    CREATE INDEX IF NOT EXISTS events_ts ON events (ts);
    """
)


def rows(sql: str, params: tuple = ()) -> list[dict]:
    return [dict(row) for row in db.execute(sql, params)]


def spent() -> float:
    return db.execute("SELECT COALESCE(SUM(cost), 0) FROM events").fetchone()[0]


def record(
    kind: str,
    team: str | None,
    conv: str | None,
    detail: str = "",
    cost: float = 0,
    wait_s: float = 0,
    latency_s: float = 0,
) -> None:
    """Append to the event log the staff dashboard reads."""
    db.execute(
        "INSERT INTO events (ts, team, conv, kind, detail, cost, wait_s, latency_s)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (time.time(), team, conv, kind, detail, cost, wait_s, latency_s),
    )


def add_message(conv: str, team: str, role: str, content: str) -> None:
    db.execute(
        "INSERT INTO messages (conv, team, role, content, forged, ts) VALUES (?, ?, ?, ?, ?, ?)",
        (conv, team, role, content, role == "user" and is_forged(content), time.time()),
    )


def history(conv: str, limit: int) -> list[dict]:
    """The last `limit` messages of a chat, oldest first, as Ollama chat messages."""
    return rows(
        "SELECT role, content FROM (SELECT * FROM messages WHERE conv = ? ORDER BY id DESC"
        " LIMIT ?) ORDER BY id",
        (conv, limit),
    )


def bucket(team: str, per_hour: int) -> Bucket:
    """The team's quota, refilled to now."""
    row = db.execute(
        "SELECT tokens, updated FROM quota WHERE team = ?", (team,)
    ).fetchone()
    bucket = Bucket(*row) if row else Bucket(per_hour, time.time())
    bucket.refill(time.time(), per_hour)
    return bucket


def save_bucket(team: str, bucket: Bucket) -> None:
    db.execute(
        "INSERT OR REPLACE INTO quota VALUES (?, ?, ?)",
        (team, bucket.tokens, bucket.updated),
    )
