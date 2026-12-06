import json
from functools import partial
from itertools import permutations
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
CONFIG = json.loads((HERE / "answers.json").read_text())
PUZZLE_LIST = CONFIG["puzzles"]
# The container has the flag at /flag.txt; running locally falls back to src/flag.txt.
FLAG_FILE = Path("/flag.txt") if Path("/flag.txt").exists() else HERE / "flag.txt"
FLAG = FLAG_FILE.read_text().strip()
PASS_SCORE = 10  # minimum score that reveals the flag


def public(p):
    if p.get("mode") == "point":
        return {"src": p["src"], "mode": "point", "picks": len(p["masks"] or [None])}
    # Decoys (no answers) report 1 pick like a normal photo, so they can't be told apart.
    return {
        "src": p["src"],
        "cols": p["cols"],
        "rows": p["rows"],
        "picks": max(1, len(p["answers"])),
    }


def is_correct(p, pick):
    """Score one round. Raises ValueError on a malformed pick."""
    if not isinstance(pick, list):
        raise ValueError
    if p.get("mode") == "point":
        # pick is [] (nothing erased) or a list of [x, y] clicks, each a fraction of the
        # image size. Each click must land in a different spot's area. A decoy has no
        # masks: only "nothing erased" is right.
        masks = p["masks"]
        if len(pick) > 10:
            raise ValueError
        for pt in pick:
            if (
                not isinstance(pt, list)
                or len(pt) != 2
                or any(type(v) not in (int, float) or not 0 <= v <= 1 for v in pt)
            ):
                raise ValueError
        if not pick or masks is None:
            return not pick and masks is None
        if len(pick) != len(masks):
            return False

        def hit(mask, pt):
            h, w = len(mask), len(mask[0])
            return mask[min(int(pt[1] * h), h - 1)][min(int(pt[0] * w), w - 1)] == "1"

        return any(
            all(hit(m, pt) for m, pt in zip(order, pick))
            for order in permutations(masks)
        )
    cells = p["cols"] * p["rows"]
    if any(type(c) is not int or not 0 <= c < cells for c in pick) or len(
        set(pick)
    ) != len(pick):
        raise ValueError
    return sorted(pick) == sorted(p["answers"])


PUZZLES = json.dumps({"puzzles": [public(p) for p in PUZZLE_LIST]}).encode()
MAX_BODY = 1024


class Handler(SimpleHTTPRequestHandler):
    server_version = "whackamole"
    sys_version = ""
    timeout = 10  # idle sockets must not hold a thread forever

    def send_json(self, status, body):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        if not self.path.startswith("/api/"):
            long_cache = self.path.startswith("/img/")
            self.send_header(
                "Cache-Control", "public, max-age=86400" if long_cache else "no-cache"
            )
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)

    def do_GET(self):
        if self.path == "/api/puzzles":
            return self.send_json(200, PUZZLES)
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/submit":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise ValueError
            picks = json.loads(self.rfile.read(length))["picks"]
            if not isinstance(picks, list) or len(picks) != len(PUZZLE_LIST):
                raise ValueError
            score = sum(is_correct(p, pick) for p, pick in zip(PUZZLE_LIST, picks))
        except (ValueError, KeyError, TypeError):
            return self.send_json(400, {"error": "bad request"})
        # Below the pass mark, say only that it failed: an exact score on every
        # attempt lets a script change one round at a time and climb to a pass.
        result = {"total": len(PUZZLE_LIST), "pass": PASS_SCORE}
        if score >= PASS_SCORE:
            result["score"] = score
            result["flag"] = FLAG
        self.send_json(200, result)

    def log_message(self, format, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = (
        128  # default of 5 refuses connections when many players load at once
    )


if __name__ == "__main__":
    server = Server(("0.0.0.0", 8080), partial(Handler, directory=str(STATIC)))
    print("listening on :8080", flush=True)
    server.serve_forever()
