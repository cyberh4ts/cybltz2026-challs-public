"""Advent Calendar: 24 chained time-lock puzzles that share one modulus.

Door d opens with W(d*T) = 2^(2^(d*T)) mod n, so each door sits T squarings
after the one before and no server is needed: anyone can keep squaring. The
workshop holds the factorization, so it posts each day's answer at
/api/key/<d> once the date arrives.

The intended bug: every door's secret follows Rivest's LCS35 format and ends
with the seed for p. Opening any door factors n, and with phi(n) every
later door's answer is one modular exponentiation away.
"""

import datetime
import os
import secrets

from flask import Flask, abort, jsonify, request

from doors import DOORS
from timelock import TimeLock

FLAG = os.environ.get("FLAG", "CYBLTZ2026{test_flag}")

# The calendar date is pinned instead of read from the clock, so the challenge
# behaves the same before the event, on the day and after midnight in any
# server timezone.
TODAY = datetime.date.fromisoformat(os.environ.get("CALENDAR_TODAY", "2026-12-05"))

# Squarings between doors: about a day on an FPGA like Cryptophage, which did
# LCS35's 7.97e13 squarings in roughly two months.
SQUARINGS_PER_DOOR = 1 << 40

# Rivest's generator asks for one large random seed per prime. Fixed seeds keep
# n and every door stable across restarts; unset, fresh ones are drawn.
PUZZLE = TimeLock(
    int(os.environ.get("PUZZLE_P_SEED") or secrets.randbits(128)),
    int(os.environ.get("PUZZLE_Q_SEED") or secrets.randbits(256)),
)


def unlocked_doors() -> int:
    """How many doors are open: none before December, all 24 from Christmas Eve."""
    if TODAY.month != 12:
        return 0
    return min(TODAY.day, len(DOORS))


UNLOCKED = unlocked_doors()
if not 1 <= UNLOCKED < len(DOORS):
    raise SystemExit(
        f"CALENDAR_TODAY={TODAY} opens {UNLOCKED} doors; it must open door 1 "
        "and keep door 24 shut (1-23 December)"
    )
ANSWERS = [PUZZLE.answer(day * SQUARINGS_PER_DOOR) for day in range(1, len(DOORS) + 1)]
CALENDAR = {
    "today_label": f"{TODAY:%A}, {TODAY.day} {TODAY:%B %Y}",
    "unlocked": UNLOCKED,
    "puzzle": {
        "n": format(PUZZLE.n, "x"),
        "t": SQUARINGS_PER_DOOR,
        "rule": "door d opens with W(d*t), where W(0) = 2 and "
        "W(i+1) = W(i)^2 mod n; secret = z XOR W(d*t)",
    },
    "doors": [
        {
            "day": day,
            "z": format(
                PUZZLE.seal(f"{title}\n{icon}\n{body.format(flag=FLAG)}", answer),
                "x",
            ),
        }
        for day, ((title, icon, body), answer) in enumerate(
            zip(DOORS, ANSWERS), start=1
        )
    ],
}

app = Flask(__name__)


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/calendar")
def calendar():
    return jsonify(CALENDAR)


@app.get("/api/key/<int:day>")
def door_key(day):
    if not 1 <= day <= len(DOORS):
        abort(404)
    if day > UNLOCKED:
        return (
            jsonify(
                {
                    "error": "no peeking",
                    "message": f"Door {day} opens on {day} December. "
                    "You're welcome to square your way there.",
                }
            ),
            403,
        )
    return jsonify({"day": day, "key": format(ANSWERS[day - 1], "x")})


@app.get("/healthz")
def healthz():
    return "ok"


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "not found"}), 404


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=5000, threads=16)
