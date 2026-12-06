import os
import sqlite3

from crypto import (
    derive_key,
    generate_server_challenge,
    verify_credential,
)
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
)

# SECRET_KEY and ADMIN_PASSWORD are read from the environment if set, otherwise
# generated once per process. Under `gunicorn --preload` this module is imported
# once in the master before it forks, so a generated key is shared by every
# worker (and the controller's enrolment secret stays unknown to players).
SECRET_KEY = os.environ.get("SECRET_KEY", os.urandom(32).hex())
FLAG = os.environ.get("FLAG", "CYBLTZ2026{test_flag}")
ADMIN_USERNAME = "controller"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", os.urandom(32).hex())
DB_PATH = os.environ.get("DB_PATH", "/tmp/users.db")

app = Flask(__name__)
app.secret_key = SECRET_KEY
# Handshake bodies are a username plus three 8-byte hex fields, so a few hundred
# bytes. Cap the request size well above that: an oversized body is rejected with
# 413 before a worker buffers it, rather than being read into memory.
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024


def get_db():
    # A busy timeout lets concurrent workers wait for the lock instead of
    # failing when several requests write at once.
    return sqlite3.connect(DB_PATH, timeout=10)


def init_db():
    """Create the schema and seed the controller account. Runs at import, so
    under `gunicorn --preload` it happens once in the master before it forks and
    the workers never race to initialize the same fresh database."""
    with get_db() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, key BLOB NOT NULL)"
        )
        conn.execute(
            "INSERT OR IGNORE INTO users (username, key) VALUES (?, ?)",
            (ADMIN_USERNAME, derive_key(ADMIN_USERNAME, ADMIN_PASSWORD)),
        )


init_db()


def error(msg, status=400):
    return jsonify({"error": msg}), status


def request_data():
    # A JSON body that isn't an object (array, string, number, null) has no
    # `.get`, so fall back to the form dict instead of crashing on `.get`.
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else request.form


def lookup_key(username):
    # Return the stored key for an enrolled user, or None if the name is empty,
    # not UTF-8 encodable (a lone surrogate from a JSON \uD800 escape can't be an
    # enrolled name and would raise when SQLite binds it), or simply unknown.
    if not username:
        return None
    try:
        username.encode("utf-8")
    except UnicodeEncodeError:
        return None
    with get_db() as conn:
        row = conn.execute(
            "SELECT key FROM users WHERE username = ?", (username,)
        ).fetchone()
    return row[0] if row else None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    msg = None
    ok = False
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            msg = "Username and password are required."
        else:
            try:
                with get_db() as conn:
                    conn.execute(
                        "INSERT INTO users (username, key) VALUES (?, ?)",
                        (username, derive_key(username, password)),
                    )
                msg = "Registered as '{}'. You can now log in.".format(username)
                ok = True
            except sqlite3.IntegrityError:
                # username is the PRIMARY KEY, so a duplicate is rejected here
                # rather than by a separate check-then-insert (which could race).
                msg = "Username already exists."
            except sqlite3.OperationalError:
                # e.g. the tmpfs-backed database is full — degrade to a friendly
                # message instead of a 500.
                msg = "Enrolment is temporarily unavailable. Please try again later."
    return render_template("register.html", msg=msg, ok=ok)


@app.route("/dashboard")
def dashboard():
    if not session.get("name"):
        return redirect("/login")

    name = session["name"]
    is_admin = name == ADMIN_USERNAME
    return render_template(
        "dashboard.html", name=name, is_admin=is_admin, flag=FLAG if is_admin else None
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/api/challenge", methods=["POST"])
def api_challenge():
    data = request_data()
    username = str(data.get("username", "")).strip()
    if lookup_key(username) is None:
        return error("Unknown user", 404)

    return jsonify(
        {
            "server_challenge": generate_server_challenge().hex(),
            "username": username,
        }
    )


@app.route("/api/auth", methods=["POST"])
def api_auth():
    data = request_data()

    username = str(data.get("username", "")).strip()
    client_challenge_hex = str(data.get("client_challenge", ""))
    client_credential_hex = str(data.get("client_credential", ""))
    server_challenge_hex = str(data.get("server_challenge", ""))

    try:
        client_challenge = bytes.fromhex(client_challenge_hex)
        client_credential = bytes.fromhex(client_credential_hex)
        server_challenge = bytes.fromhex(server_challenge_hex)
    except ValueError:
        return error("Invalid hex encoding")

    if any(
        len(b) != 8 for b in (client_challenge, client_credential, server_challenge)
    ):
        return error(
            "client_challenge, client_credential and server_challenge "
            "must each be exactly 8 bytes (16 hex chars)"
        )

    user_key = lookup_key(username)
    if user_key is None:
        return error("Unknown user", 404)

    if verify_credential(
        client_challenge, server_challenge, client_credential, user_key
    ):
        session["name"] = username
        return jsonify({"authenticated": True, "message": "Authentication successful"})
    else:
        return jsonify(
            {"authenticated": False, "message": "Authentication failed"}
        ), 401


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
