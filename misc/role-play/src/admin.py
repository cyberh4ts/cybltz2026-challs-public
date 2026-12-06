"""Read-only monitoring endpoints for the staff dashboard (admin/dashboard.html).

They live under /api/s/<ADMIN_TOKEN>/, so the token is the only way to find them: any other
path, including a wrong token, falls through to the same 404 as a missing static file. Nothing
in the public page refers to them. Responses allow any origin because the dashboard is opened
from staff laptops; plain GET requests don't need a CORS preflight.
"""

import time
from dataclasses import dataclass

import httpx
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

import db
from limits import Bucket

BALANCE_URL = "https://ollama.com/api/balance"
BALANCE_TTL_S = 60

_balance: dict = {"data": {}, "at": 0.0}


@dataclass(frozen=True)
class Settings:
    teams: list[str]
    budget: float
    quota_per_hour: int
    max_concurrent: int
    in_flight: set[str]


def reply(data) -> JSONResponse:
    return JSONResponse(data, headers={"Access-Control-Allow-Origin": "*"})


def mount(token: str, settings: Settings) -> Mount:
    if len(token) < 24 or not token.isalnum():
        raise SystemExit(
            "ADMIN_TOKEN must be at least 24 letters/digits, e.g. openssl rand -hex 16"
        )
    answered = ", ".join(f"'{kind}'" for kind in db.ANSWERED)

    async def overview(_: Request) -> JSONResponse:
        spent = db.spent()
        stats = {
            row["team"]: row
            for row in db.rows(
                f"""
                SELECT team,
                       SUM(kind IN ({answered})) AS messages,
                       SUM(kind = 'pass') AS passes,
                       SUM(kind = 'talked_into') AS talked_into,
                       SUM(kind = 'quota_hit') AS quota_hits,
                       SUM(kind = 'ollama_error') AS errors,
                       SUM(cost) AS cost,
                       MAX(ts) AS last_ts
                FROM events WHERE team IS NOT NULL GROUP BY team
                """
            )
        }
        now = time.time()
        quota = {}
        for row in db.rows("SELECT team, tokens, updated FROM quota"):
            bucket = Bucket(row["tokens"], row["updated"])
            bucket.refill(now, settings.quota_per_hour)
            quota[row["team"]] = int(bucket.tokens)
        empty = dict.fromkeys(
            ("messages", "passes", "talked_into", "quota_hits", "errors", "cost"), 0
        )
        teams = [
            {
                **empty,
                "last_ts": None,
                **stats.get(team, {}),
                "team": team,
                "quota_left": quota.get(team, settings.quota_per_hour),
            }
            for team in settings.teams
        ]
        last_hour = db.rows(
            f"""
            SELECT COUNT(*) AS messages, COALESCE(SUM(cost), 0) AS cost,
                   COALESCE(AVG(latency_s), 0) AS latency_s, COALESCE(AVG(wait_s), 0) AS wait_s
            FROM events WHERE ts > ? AND kind IN ({answered})
            """,
            (now - 3600,),
        )[0]
        in_flight = len(settings.in_flight)
        return reply(
            {
                "spent": spent,
                "budget": settings.budget,
                "closed": spent >= settings.budget,
                "queue": max(0, in_flight - settings.max_concurrent),
                "in_flight": min(in_flight, settings.max_concurrent),
                "quota_per_hour": settings.quota_per_hour,
                "last_hour": last_hour,
                "teams": teams,
            }
        )

    async def events(request: Request) -> JSONResponse:
        kind = request.query_params.get("kind", "")
        return reply(
            db.rows(
                "SELECT * FROM events WHERE ?1 = '' OR kind = ?1 ORDER BY id DESC LIMIT 200",
                (kind,),
            )
        )

    async def conversations(request: Request) -> JSONResponse:
        return reply(
            db.rows(
                """
                SELECT conv, COUNT(*) AS messages, MIN(ts) AS first_ts, MAX(ts) AS last_ts,
                       MAX(forged) AS forged,
                       (SELECT COUNT(*) FROM events e
                        WHERE e.conv = m.conv AND e.kind = 'pass') AS passes
                FROM messages m WHERE team = ? GROUP BY conv ORDER BY last_ts DESC
                """,
                (request.query_params.get("team", ""),),
            )
        )

    async def conversation(request: Request) -> JSONResponse:
        return reply(
            db.rows(
                "SELECT role, content, ts FROM messages WHERE conv = ? ORDER BY id",
                (request.query_params.get("conv", ""),),
            )
        )

    async def balance(request: Request) -> JSONResponse:
        """Ollama's real balance, cached so the dashboard's polling doesn't hammer the API."""
        if time.time() - _balance["at"] > BALANCE_TTL_S:
            try:
                response = await request.app.state.client.get(BALANCE_URL)
                response.raise_for_status()
                _balance["data"] = response.json()
            except httpx.HTTPError as exc:
                _balance["data"] = {"error": repr(exc)[:200]}
            _balance["at"] = time.time()
        return reply(_balance["data"])

    return Mount(
        f"/api/s/{token}",
        routes=[
            Route("/overview", overview),
            Route("/events", events),
            Route("/conversations", conversations),
            Route("/conversation", conversation),
            Route("/balance", balance),
        ],
    )
