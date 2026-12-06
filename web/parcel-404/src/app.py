"""ByteExpress -- Parcel 404 challenge application."""

import logging
import re
import secrets
import sqlite3

import auth
import database
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

INTEGRATION_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,47}$")
# Defence-in-depth: the integration name becomes a path segment under the key
# directory, so reject anything that could alter the resolved path regardless of
# what the regex above permits.
INTEGRATION_NAME_FORBIDDEN = ("/", "\\", "..", "\x00")
ACTIVE_STATUSES = ("sorting", "investigation", "in_transit")
KNOWN_STATUSES = {
    "sorting",
    "investigation",
    "in_transit",
    "delivered",
    "returned",
    "rejected",
    "lost",
}

# The entrypoint.sh script (run as root at container startup) generates this
# file so that the Flask session-signing secret is stable across gunicorn
# worker processes but not baked into the image. When running standalone
# outside the container (e.g. local development), the file won't exist yet,
# so we fall back to an in-memory random key -- this makes the skeleton
# runnable on its own, at the cost of session cookies not surviving a
# process restart in that mode.
FLASK_SECRET_PATH = "/app/data/flask_secret"


def _load_secret_key() -> str:
    """Load the Flask SECRET_KEY from the file written by entrypoint.sh.

    Falls back to a freshly generated in-memory secret if the file does not
    exist, which is expected when running this app outside its container
    (e.g. `python app.py` on a dev machine).
    """
    try:
        with open(FLASK_SECRET_PATH, "r") as f:
            secret = f.read().strip()
        if secret:
            return secret
    except OSError:
        pass
    return secrets.token_hex(32)


app = Flask(__name__)
app.config["SECRET_KEY"] = _load_secret_key()
app.config["DEBUG"] = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

# Use a distinct session cookie name so Flask's own session cookie never
# collides with the JWT auth cookie, which will be named "token" (see
# Requirement 2.1 / auth.py, added in Task 3.x).
app.config["SESSION_COOKIE_NAME"] = "flask_session"
app.logger.setLevel(logging.INFO)

database.init_db()


def normalize_username(username: str) -> str:
    return username.strip().lower()


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = normalize_username(request.form.get("username", ""))
        password = request.form.get("password", "")
        confirmation = request.form.get("password_confirmation", "")

        if not username:
            error = "Username is required."
        elif len(username) > 64 or len(password) > 128:
            error = "Username or password is too long."
        elif username == "dispatcher":
            error = "That username is reserved."
        elif not password:
            error = "Password is required."
        elif password != confirmation:
            error = "Passwords do not match."
        elif database.get_user(username) is not None:
            error = "That username is already registered."
        else:
            try:
                database.create_user(username, generate_password_hash(password))
            except sqlite3.IntegrityError:
                error = "That username is already registered."
            else:
                flash("Account created. Please log in.")
                return redirect(url_for("login"))

    return render_template("register.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = normalize_username(request.form.get("username", ""))
        password = request.form.get("password", "")
        user = database.get_user(username) if username else None

        if (
            len(password) <= 128
            and user is not None
            and check_password_hash(user["password_hash"], password)
        ):
            token = auth.issue_token(username)
            response = make_response(redirect(url_for("account")))
            response.set_cookie("token", token, httponly=True, samesite="Lax", path="/")
            return response

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    auth.require_user()
    response = make_response(redirect(url_for("index")))
    response.delete_cookie("token", path="/")
    return response


@app.route("/account", methods=["GET"])
def account():
    payload = auth.require_customer()
    return render_template("account.html", username=payload["sub"])


def _integration_response(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "signing_reference": row["key_id"],
        "key_id": row["key_id"],
        "webhook_url": row["webhook_url"],
        "status": "active",
    }


@app.route("/settings/integrations", methods=["GET"])
def integration_settings():
    auth.require_customer()
    return render_template("integrations.html")


@app.route("/api/integrations", methods=["GET"])
def list_integrations():
    payload = auth.require_customer()
    return jsonify(
        [
            _integration_response(row)
            for row in database.get_integrations(payload["sub"])
        ]
    )


@app.route("/api/integrations", methods=["POST"])
def create_integration():
    payload = auth.require_customer()
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", ""))
    webhook_url = str(data.get("webhook_url", ""))
    secret = str(data.get("secret", "")).strip()

    if not INTEGRATION_NAME_RE.fullmatch(name) or any(
        bad in name for bad in INTEGRATION_NAME_FORBIDDEN
    ):
        return jsonify({"error": "Invalid integration name."}), 400
    if not secret or len(secret) > 128:
        return jsonify({"error": "Invalid integration secret."}), 400

    integration_id = None
    try:
        with database.connect() as conn:
            integration_id = database.create_integration(
                payload["sub"], name, webhook_url, conn=conn
            )
            key_id = f"integrations/{integration_id}/{name}.key"
            key_path = database.integration_key_path(key_id)
            key_path.parent.mkdir(parents=True, exist_ok=True)
            key_path.write_text(secret, encoding="utf-8")
            database.update_integration_key_id(integration_id, key_id, conn=conn)
            conn.commit()
            row = conn.execute(
                "SELECT * FROM integrations WHERE id = ?", (integration_id,)
            ).fetchone()
            return jsonify(_integration_response(row)), 201
    except ValueError:
        return jsonify({"error": "Integration limit reached."}), 409
    except OSError:
        if integration_id is not None:
            database.delete_integration(integration_id)
        return jsonify({"error": "Could not create integration."}), 500


@app.route("/track", methods=["GET"])
def track():
    tracking = request.args.get("id", "").strip().upper()
    parcel = database.get_parcel(tracking) if tracking else None
    message = "We could not find that parcel. Please verify the tracking number and your expectations."
    return render_template(
        "track.html",
        tracking=tracking if parcel else "",
        parcel=parcel,
        message=message,
    )


@app.route("/faq", methods=["GET"])
def faq():
    return render_template("faq.html")


@app.route("/staff", methods=["GET"])
def staff():
    # Any authenticated user (customer or staff) can view the console shell
    # and its static assets -- this mirrors /settings/integrations, which is
    # likewise viewable by any logged-in customer while the underlying data
    # endpoints enforce the real authorization boundary. The data itself
    # (/api/dispatch/queues, /api/dispatch/parcels, /api/dispatch/manifests/<tracking>)
    # still requires auth.require_staff(), so viewing this page grants no extra access.
    auth.require_user()
    return render_template("staff.html")


def _dispatch_parcel(row):
    return {
        "tracking": row["tracking"],
        "status": row["status"],
        "classification": row["classification"],
        "sender": row["sender"],
        "recipient": row["recipient"],
        "manifest": f"/api/dispatch/manifests/{row['tracking']}",
    }


@app.route("/api/dispatch/queues", methods=["GET"])
def dispatch_queues():
    auth.require_staff()
    return jsonify(
        [
            {"queue": row["status"], "count": row["n"]}
            for row in database.get_parcel_counts_by_status()
        ]
    )


@app.route("/api/dispatch/parcels", methods=["GET"])
def dispatch_parcels():
    auth.require_staff()
    status = request.args.get("status", "active").strip().lower()
    if status in ("", "active"):
        rows = database.get_parcels_by_statuses(ACTIVE_STATUSES)
    elif status in KNOWN_STATUSES:
        rows = database.get_parcels_by_status(status)
    else:
        rows = []
    return jsonify([_dispatch_parcel(row) for row in rows])


@app.route("/api/dispatch/manifests/<tracking>", methods=["GET"])
def dispatch_manifest(tracking):
    auth.require_staff()
    row = database.get_parcel_full(tracking.strip().upper())
    if row is None:
        abort(404)
    return jsonify(
        {
            "tracking": row["tracking"],
            "status": row["status"],
            "classification": row["classification"],
            "sender": row["sender"],
            "recipient": row["recipient"],
            "handled_by": row["handled_by"],
            "contents": row["contents"],
        }
    )


def _wants_json() -> bool:
    return request.path.startswith("/api/")


@app.errorhandler(401)
def unauthorized(error):
    # A custom response (e.g. the "KID <path> not found" message from
    # auth.require_user) is passed through unchanged.
    if isinstance(error, HTTPException) and error.response is not None:
        return error.response
    message = "Authentication required."
    if _wants_json():
        return jsonify({"error": message}), 401
    return render_template(
        "error.html", status=401, title="Unauthorized", message=message
    ), 401


@app.errorhandler(403)
def forbidden(error):
    message = getattr(error, "description", None) or "Access denied."
    if isinstance(error, HTTPException) and error.response is not None:
        return error.response
    if _wants_json():
        return jsonify({"error": message}), 403
    return render_template(
        "error.html", status=403, title="Forbidden", message=message
    ), 403


@app.errorhandler(404)
def not_found(error):
    message = "The requested parcel route could not be found."
    if _wants_json():
        return jsonify({"error": "Not found."}), 404
    return render_template(
        "error.html", status=404, title="Not Found", message=message
    ), 404


@app.errorhandler(500)
def server_error(error):
    message = "A routing exception interrupted this delivery."
    if _wants_json():
        return jsonify({"error": "Internal server error."}), 500
    return render_template(
        "error.html", status=500, title="Service Error", message=message
    ), 500


if __name__ == "__main__":
    # Local development entrypoint only. In the container, gunicorn imports
    # this module and serves the `app` object directly (see entrypoint.sh /
    # Dockerfile from Task 1.1) -- this block is never executed there.
    app.run(host="0.0.0.0", port=5000, debug=False)
