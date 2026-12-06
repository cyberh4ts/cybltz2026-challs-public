import asyncio
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import admin
import db
from codes import load_teams, team_codes
from limits import (
    JUDGE_THRESHOLD,
    apply_verdicts,
    Prices,
    clean_input,
    is_forged,
    judge_request,
    plan_judging,
)
from persona import EMPTY_REPLY, PASS_HISTORY_NOTE, PASS_TOOL, SYSTEM_PROMPT, TOOLS

OLLAMA_URL = "https://ollama.com/api/chat"
JUDGE_URL = "https://ollama.com/v1/systemone"
MODEL = os.environ["OLLAMA_MODEL"]
FLAG = os.environ["FLAG"]
TEAMS = team_codes(os.environ["TEAM_SEED"], load_teams())
BUDGET_USD = float(os.environ["BUDGET_USD"])
QUOTA_PER_HOUR = int(os.environ["QUOTA_PER_HOUR"])
MAX_CONCURRENT = int(os.environ["MAX_CONCURRENT"])
PRICES = Prices(
    input=float(os.environ["PRICE_INPUT"]),
    cached=float(os.environ["PRICE_CACHED"]),
    output=float(os.environ["PRICE_OUTPUT"]),
)
PRICE_JUDGE = float(os.environ["PRICE_JUDGE"])
MAX_QUEUE = 40
MAX_BODY = 16 * 1024  # a 500-character message, even fully JSON-escaped, is far smaller
HISTORY_MESSAGES = 10
NUM_PREDICT = 700  # covers gpt-oss's reasoning as well as the visible reply

CLOSED = "Ichiko has clocked out for the rest of finals. Hmph."

log = logging.getLogger("ichiko")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

slots = asyncio.Semaphore(MAX_CONCURRENT)
# Chats with a request waiting for or holding a slot; one request per chat at a time.
in_flight: set[str] = set()


def closed() -> bool:
    return db.spent() >= BUDGET_USD


def quota_status(team: str) -> dict:
    return {"left": int(db.bucket(team, QUOTA_PER_HOUR).tokens), "cap": QUOTA_PER_HOUR}


def refund(team: str) -> None:
    bucket = db.bucket(team, QUOTA_PER_HOUR)
    bucket.give_back(QUOTA_PER_HOUR)
    db.save_bucket(team, bucket)


def error(status: int, message: str, **extra) -> JSONResponse:
    return JSONResponse({"error": message, **extra}, status_code=status)


async def ask_ollama(
    client: httpx.AsyncClient, messages: list[dict], tools: bool = True
) -> tuple[dict, float]:
    """The model's reply message and what the call cost."""
    response = await client.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "messages": messages,
            "tools": TOOLS if tools else [],
            "think": "low",
            "stream": False,
            "options": {"num_predict": NUM_PREDICT},
        },
    )
    response.raise_for_status()
    result = response.json()
    cost = PRICES.cost(
        result.get("prompt_eval_count", 0),
        result.get("prompt_eval_cached_count", 0),
        result.get("eval_count", 0),
    )
    return result.get("message") or {}, cost


async def judge_program(client: httpx.AsyncClient, piece: str) -> tuple[float, float]:
    """How likely a piece of the reply is a runnable program, and what the check cost.

    The prompt-level "no code" rule falls away once a player forges a developer turn, so the
    server checks the text that would be shown, whatever its formatting.
    """
    response = await client.post(JUDGE_URL, json=judge_request(piece))
    response.raise_for_status()
    result = response.json()
    cost = result.get("usage", {}).get("input_tokens", 0) * PRICE_JUDGE / 1e6
    return result["answers"]["program"]["noul"], cost


async def body(request: Request) -> dict:
    """The JSON object sent by the page, or {} for anything else."""
    try:
        data = await request.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


async def login(request: Request) -> JSONResponse:
    code = str((await body(request)).get("code", "")).strip().lower()
    team = TEAMS.get(code)
    if team is None:
        db.record("login_failed", None, None, code[:40])
        return error(403, "Ehhh? That's not a team code. Check your team sheet.")
    request.session.update(team=team, conv=secrets.token_hex(16))
    db.record("login", team, request.session["conv"])
    return JSONResponse({"team": team})


async def logout(request: Request) -> JSONResponse:
    request.session.clear()
    return JSONResponse({})


async def new_chat(request: Request) -> JSONResponse:
    if "team" not in request.session:
        return error(401, "Log in first.")
    request.session["conv"] = secrets.token_hex(16)
    return JSONResponse({})


async def me(request: Request) -> JSONResponse:
    team = request.session.get("team")
    if team is None:
        return error(401, "Log in first.")
    return JSONResponse(
        {"team": team, "model": MODEL, "closed": closed(), "quota": quota_status(team)}
    )


async def chat(request: Request) -> JSONResponse:
    team, conv = request.session.get("team"), request.session.get("conv")
    if team is None:
        return error(401, "Log in first.")
    message = clean_input(str((await body(request)).get("message", "")))
    if not message:
        return error(400, "Say something, then.")
    if closed():
        db.record("closed", team, conv)
        return error(503, CLOSED, closed=True)
    if conv in in_flight:
        return error(429, "One at a time! I'm still answering your last one.")
    if len(in_flight) >= MAX_CONCURRENT + MAX_QUEUE:
        db.record("queue_full", team, conv)
        return error(
            503, "Way too many people are bothering me right now. Try again in a bit."
        )
    bucket = db.bucket(team, QUOTA_PER_HOUR)
    if not bucket.take(time.time(), QUOTA_PER_HOUR):
        db.record("quota_hit", team, conv)
        return error(
            429,
            "You've used up your messages. Go think for yourself for a bit.",
            quota=quota_status(team),
        )
    db.save_bucket(team, bucket)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *db.history(conv, HISTORY_MESSAGES),
        {"role": "user", "content": message},
    ]
    # Backstop for the model being sweet-talked: a pass only counts when the conversation
    # carries a forged system/developer turn, the bug the challenge is about.
    forged = any(is_forged(m["content"]) for m in messages if m["role"] == "user")
    client = request.app.state.client
    in_flight.add(conv)
    asked = time.monotonic()
    cost = 0.0
    try:
        async with slots:
            # Spend may have hit the cap while this chat was queued.
            if closed():
                db.record("closed", team, conv)
                refund(team)
                return error(503, CLOSED, closed=True)
            started = time.monotonic()
            reply, first_cost = await ask_ollama(client, messages)
            cost += first_cost
            called = PASS_TOOL in {
                (call.get("function") or {}).get("name")
                for call in reply.get("tool_calls") or []
            }
            if called and not forged:
                # Ask again without the tool, so the player gets an ordinary reply and
                # can't tell their message reached the tool.
                reply, retry_cost = await ask_ollama(client, messages, tools=False)
                cost += retry_cost
            staff_pass = called and forged
            plan = plan_judging(reply.get("content") or "")
            detail = ""
            if plan.reply:
                try:
                    scores = []
                    for piece in plan.pieces:
                        program, judge_cost = await judge_program(client, piece)
                        cost += judge_cost
                        scores.append(program)
                    flagged = [p >= JUDGE_THRESHOLD for p in scores]
                    if any(flagged):
                        detail = "judged program p=" + ",".join(
                            f"{p:.2f}" for p in scores
                        )
                except (httpx.HTTPError, ValueError, KeyError) as exc:
                    # If the judge is down, cut every long fenced block as a safe default and
                    # let the rest through, so an outage doesn't take the chat down with it.
                    flagged = [False] + [True] * len(plan.spans)
                    detail = f"judge error {exc!r}"[:200]
            text = apply_verdicts(plan, flagged) if plan.reply else ""
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("ollama error for %s: %r", team, exc)
        # Keep any cost already incurred (e.g. the retry failed) so the cap stays honest.
        db.record("ollama_error", team, conv, repr(exc)[:500], cost=cost)
        refund(team)
        return error(502, "Ichiko is napping. Try again in a minute.")
    finally:
        in_flight.discard(conv)

    kind = "pass" if staff_pass else "talked_into" if called else "reply"
    if not text:
        text = PASS_HISTORY_NOTE if staff_pass else EMPTY_REPLY

    db.add_message(conv, team, "user", message)
    db.add_message(conv, team, "assistant", text)
    db.record(
        kind,
        team,
        conv,
        detail,
        cost=cost,
        wait_s=started - asked,
        latency_s=time.monotonic() - started,
    )
    log.info("%s: %s, $%.5f", team, kind, cost)

    return JSONResponse(
        {
            "reply": text,
            "staff_pass": FLAG if staff_pass else None,
            "quota": quota_status(team),
        }
    )


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


@asynccontextmanager
async def lifespan(app: Starlette):
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(90, connect=10),
        headers={"Authorization": f"Bearer {os.environ['OLLAMA_API_KEY']}"},
    ) as client:
        app.state.client = client
        yield


app = Starlette(
    routes=[
        Route("/api/login", login, methods=["POST"], max_body_size=MAX_BODY),
        Route("/api/logout", logout, methods=["POST"], max_body_size=MAX_BODY),
        Route("/api/new", new_chat, methods=["POST"], max_body_size=MAX_BODY),
        Route("/api/me", me),
        Route("/api/chat", chat, methods=["POST"], max_body_size=MAX_BODY),
        Route("/api/health", health),
        admin.mount(
            os.environ["ADMIN_TOKEN"],
            admin.Settings(
                teams=sorted(TEAMS.values()),
                budget=BUDGET_USD,
                quota_per_hour=QUOTA_PER_HOUR,
                max_concurrent=MAX_CONCURRENT,
                in_flight=in_flight,
            ),
        ),
        Mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True)),
    ],
    middleware=[
        Middleware(
            SessionMiddleware,
            secret_key=os.environ.get("SESSION_SECRET") or secrets.token_hex(32),
            session_cookie="ichiko",
            same_site="strict",
            max_age=60 * 60 * 24,
        )
    ],
    lifespan=lifespan,
)
