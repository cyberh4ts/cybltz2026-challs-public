"""Shared deployment regression tests (no Docker required)."""

import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import auth
import database
import jwt


@pytest.fixture
def shared_db(tmp_path, monkeypatch):
    monkeypatch.setenv("BYTEEXPRESS_DB_PATH", str(tmp_path / "shared.sqlite3"))
    monkeypatch.setenv("BYTEEXPRESS_INTEGRATION_DIR", str(tmp_path / "integrations"))
    monkeypatch.setenv("FLAG", "CYBLTZ2026{test_flag}")
    database.init_db()
    return tmp_path


def test_more_than_fifty_concurrent_registrations_and_restart(shared_db):
    def register(index):
        return database.create_user(f"team_{index}", "test_password_hash")

    with ThreadPoolExecutor(max_workers=20) as pool:
        ids = list(pool.map(register, range(80)))

    assert len(set(ids)) == 80
    database.init_db()  # Simulates workers starting on existing shared state.
    with closing(database.connect()) as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 81
        assert (
            conn.execute(
                "SELECT contents FROM parcels WHERE tracking = 'CYB-404'"
            ).fetchone()[0]
            == "CYBLTZ2026{test_flag}"
        )


def test_concurrent_integration_quota_is_atomic(shared_db):
    database.create_user("team", "test_password_hash")

    def create(index):
        try:
            return database.create_integration(
                "team", f"carrier_{index}", "https://example.invalid"
            )
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(create, range(20)))

    assert sum(result is not None for result in results) == 10
    with closing(database.connect()) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM integrations WHERE owner = 'team'"
            ).fetchone()[0]
            == 10
        )


def test_forged_staff_token_cannot_modify_other_customers(shared_db, monkeypatch):
    from app import app

    key_dir = shared_db / "keys"
    customer_key = key_dir / auth.CUSTOMER_KID
    customer_key.parent.mkdir(parents=True)
    customer_key.write_text(secrets.token_hex(32))
    monkeypatch.setenv("BYTEEXPRESS_KEY_DIR", str(key_dir))
    database.create_user("victim", "test_password_hash")
    integration_key = key_dir / "integrations/1/attacker.key"
    integration_key.parent.mkdir(parents=True)
    integration_key.write_text("attacker-secret")

    now = datetime.now(timezone.utc)
    claims = {
        "sub": "victim",
        "aud": "byteexpress",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    forged = jwt.encode(
        claims,
        "attacker-secret",
        algorithm="HS256",
        headers={"kid": "integrations/1/attacker.key"},
    )
    with app.test_client() as client:
        client.set_cookie("token", forged)
        assert client.get("/api/integrations").status_code == 403
        claims["sub"] = "dispatcher"
        staff_token = jwt.encode(
            claims,
            "attacker-secret",
            algorithm="HS256",
            headers={"kid": "integrations/1/attacker.key"},
        )
        client.set_cookie("token", staff_token)
        assert client.get("/api/dispatch/queues").status_code == 200
