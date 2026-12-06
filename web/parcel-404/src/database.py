import os
import secrets
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash

APP_ROOT = Path(__file__).resolve().parent
CONTAINER_ROOT = Path("/app")
DEFAULT_DB_PATH = (
    str(CONTAINER_ROOT / "data" / "byteexpress.sqlite3")
    if CONTAINER_ROOT.exists()
    else str(APP_ROOT / "data" / "byteexpress.sqlite3")
)
DEFAULT_INTEGRATION_DIR = (
    str(CONTAINER_ROOT / "keys" / "integrations")
    if CONTAINER_ROOT.exists()
    else str(APP_ROOT / "keys" / "integrations")
)
DEFAULT_FLAG = "CYBLTZ2026{example_flag}"


# (tracking, status, classification, sender, recipient, contents, handled_by)
SEED_PARCELS = [
    (
        "CYB-392",
        "delivered",
        "STANDARD",
        "ByteExpress Intake",
        "Case Review",
        None,
        "dispatcher",
    ),
    ("CYB-400", "rejected", "STANDARD", "Legacy Client", "Sorting Desk", None, None),
    ("CYB-401", "investigation", "PRIORITY", "Unknown", "Security Review", None, None),
    (
        "CYB-403",
        "investigation",
        "PRIORITY",
        "Access Control",
        "Dispatch Review",
        None,
        None,
    ),
    ("CYB-404", "lost", "SEALED", "CYBERBLITZ", "CLASSIFIED", DEFAULT_FLAG, None),
    ("CYB-405", "returned", "STANDARD", "QA Lab", "Sender", None, None),
    ("CYB-418", "delivered", "STANDARD", "Kitchenware Co", "Break Room", None, None),
    ("CYB-451", "sorting", "STANDARD", "Records", "Legal Hold", None, None),
    ("CYB-500", "delivered", "STANDARD", "Ops Desk", "Archive", None, None),
    (
        "CYB-502",
        "in_transit",
        "PRIORITY",
        "Partner Carrier",
        "ByteExpress Hub",
        None,
        None,
    ),
    ("CYB-1337", "delivered", "STANDARD", "Parts Vendor", "Build Desk", None, None),
]


def db_path() -> str:
    return os.environ.get("BYTEEXPRESS_DB_PATH", DEFAULT_DB_PATH)


def integration_dir() -> Path:
    return Path(
        os.environ.get("BYTEEXPRESS_INTEGRATION_DIR", DEFAULT_INTEGRATION_DIR)
    ).resolve()


def integration_key_path(key_id: str) -> Path:
    # key_id already ends in .key (e.g. "integrations/1/test.key"); the same
    # value is used verbatim as the JWT kid, so no suffix is added here.
    relative = key_id.removeprefix("integrations/")
    return (integration_dir() / relative).resolve()


def connect() -> sqlite3.Connection:
    path = Path(db_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            is_staff INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS parcels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking TEXT UNIQUE NOT NULL,
            owner TEXT,
            status TEXT NOT NULL,
            classification TEXT,
            sender TEXT,
            recipient TEXT,
            contents TEXT,
            handled_by TEXT
        );

        CREATE TABLE IF NOT EXISTS integrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner TEXT NOT NULL,
            name TEXT NOT NULL,
            webhook_url TEXT,
            key_id TEXT NOT NULL DEFAULT ''
        );
        """
    )


def _seed(conn: sqlite3.Connection) -> None:
    if (
        conn.execute("SELECT 1 FROM users WHERE username = 'dispatcher'").fetchone()
        is None
    ):
        random_password = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO users (username, password_hash, is_staff) VALUES (?, ?, 1)",
            ("dispatcher", generate_password_hash(random_password)),
        )

    for (
        tracking,
        status,
        classification,
        sender,
        recipient,
        contents,
        handled_by,
    ) in SEED_PARCELS:
        conn.execute(
            """
            INSERT OR IGNORE INTO parcels
                (tracking, owner, status, classification, sender, recipient, contents, handled_by)
            VALUES (?, NULL, ?, ?, ?, ?, ?, ?)
            """,
            (tracking, status, classification, sender, recipient, contents, handled_by),
        )


def refresh_flag(
    flag: str | None = None, conn: sqlite3.Connection | None = None
) -> None:
    own_conn = conn is None
    conn = conn or connect()
    try:
        flag = flag if flag is not None else (os.environ.get("FLAG") or DEFAULT_FLAG)
        conn.execute(
            "UPDATE parcels SET contents = ? WHERE tracking = ?",
            (flag, "CYB-404"),
        )
        if own_conn:
            conn.commit()
    finally:
        if own_conn:
            conn.close()


def reconcile_integrations(conn: sqlite3.Connection | None = None) -> None:
    own_conn = conn is None
    conn = conn or connect()
    try:
        integration_dir()
        rows = conn.execute("SELECT id, key_id FROM integrations").fetchall()
        for row in rows:
            key_id = row["key_id"]
            if not key_id:
                conn.execute("DELETE FROM integrations WHERE id = ?", (row["id"],))
                continue
            key_path = integration_key_path(key_id)
            if not key_path.is_file():
                conn.execute("DELETE FROM integrations WHERE id = ?", (row["id"],))
        if own_conn:
            conn.commit()
    finally:
        if own_conn:
            conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        _create_schema(conn)
        conn.execute("BEGIN IMMEDIATE")
        _seed(conn)
        refresh_flag(conn=conn)
        reconcile_integrations(conn=conn)
        conn.commit()


def get_user(username: str, conn: sqlite3.Connection | None = None):
    own_conn = conn is None
    conn = conn or connect()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE username = ?", (username.lower(),)
        ).fetchone()
    finally:
        if own_conn:
            conn.close()


def create_user(
    username: str, password_hash: str, conn: sqlite3.Connection | None = None
) -> int:
    own_conn = conn is None
    conn = conn or connect()
    try:
        cursor = conn.execute(
            "INSERT INTO users (username, password_hash, is_staff) VALUES (?, ?, 0)",
            (username.lower(), password_hash),
        )
        if own_conn:
            conn.commit()
        return int(cursor.lastrowid)
    finally:
        if own_conn:
            conn.close()


def get_parcel(tracking: str, conn: sqlite3.Connection | None = None):
    own_conn = conn is None
    conn = conn or connect()
    try:
        return conn.execute(
            """
            SELECT tracking, owner, status, classification, sender, recipient, handled_by
            FROM parcels
            WHERE tracking = ? AND status != 'lost'
            """,
            (tracking,),
        ).fetchone()
    finally:
        if own_conn:
            conn.close()


def get_parcel_full(tracking: str, conn: sqlite3.Connection | None = None):
    own_conn = conn is None
    conn = conn or connect()
    try:
        return conn.execute(
            "SELECT * FROM parcels WHERE tracking = ?", (tracking,)
        ).fetchone()
    finally:
        if own_conn:
            conn.close()


def get_parcel_counts_by_status(conn: sqlite3.Connection | None = None):
    own_conn = conn is None
    conn = conn or connect()
    try:
        return conn.execute(
            "SELECT status, COUNT(*) AS n FROM parcels GROUP BY status ORDER BY status"
        ).fetchall()
    finally:
        if own_conn:
            conn.close()


def get_parcels_by_status(status: str, conn: sqlite3.Connection | None = None):
    own_conn = conn is None
    conn = conn or connect()
    try:
        return conn.execute(
            "SELECT * FROM parcels WHERE status = ? ORDER BY tracking", (status,)
        ).fetchall()
    finally:
        if own_conn:
            conn.close()


def get_parcels_by_statuses(
    statuses: tuple[str, ...], conn: sqlite3.Connection | None = None
):
    own_conn = conn is None
    conn = conn or connect()
    try:
        placeholders = ",".join("?" for _ in statuses)
        return conn.execute(
            f"SELECT * FROM parcels WHERE status IN ({placeholders}) ORDER BY tracking",
            statuses,
        ).fetchall()
    finally:
        if own_conn:
            conn.close()


def create_integration(
    owner: str, name: str, webhook_url: str, conn: sqlite3.Connection | None = None
) -> int:
    own_conn = conn is None
    conn = conn or connect()
    try:
        # Reserve the write lock before checking the per-account quota so two
        # concurrent requests cannot both pass the check.
        conn.execute("BEGIN IMMEDIATE")
        count = conn.execute(
            "SELECT COUNT(*) AS n FROM integrations WHERE owner = ?", (owner,)
        ).fetchone()["n"]
        if count >= 10:
            raise ValueError("integration limit reached")
        cursor = conn.execute(
            "INSERT INTO integrations (owner, name, webhook_url, key_id) VALUES (?, ?, ?, '')",
            (owner, name, webhook_url),
        )
        if own_conn:
            conn.commit()
        return int(cursor.lastrowid)
    finally:
        if own_conn:
            conn.close()


def update_integration_key_id(
    integration_id: int, key_id: str, conn: sqlite3.Connection | None = None
) -> None:
    own_conn = conn is None
    conn = conn or connect()
    try:
        conn.execute(
            "UPDATE integrations SET key_id = ? WHERE id = ?", (key_id, integration_id)
        )
        if own_conn:
            conn.commit()
    finally:
        if own_conn:
            conn.close()


def delete_integration(
    integration_id: int, conn: sqlite3.Connection | None = None
) -> None:
    own_conn = conn is None
    conn = conn or connect()
    try:
        conn.execute("DELETE FROM integrations WHERE id = ?", (integration_id,))
        if own_conn:
            conn.commit()
    finally:
        if own_conn:
            conn.close()


def get_integrations(owner: str, conn: sqlite3.Connection | None = None):
    own_conn = conn is None
    conn = conn or connect()
    try:
        return conn.execute(
            "SELECT * FROM integrations WHERE owner = ? ORDER BY id", (owner,)
        ).fetchall()
    finally:
        if own_conn:
            conn.close()
