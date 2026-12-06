import logging
import os
import queue
import re
import secrets
import shutil
import sqlite3
import threading
import time
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import quote, urlparse

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
    Response,
)
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "folio.db"))
DB_DIR = os.path.dirname(DB_PATH)
if DB_DIR:
    os.makedirs(DB_DIR, exist_ok=True)
APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://127.0.0.1:5000")
REVIEW_SIGNATURE = (
    os.environ.get("FLAG")
    or os.environ.get("REVIEW_SIGNATURE")
    or "review_local_development"
)
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "reviewer")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", secrets.token_urlsafe(24))
BOT_DWELL_SECONDS = float(os.environ.get("BOT_DWELL_SECONDS", "2"))
MAX_BACKDROP_LENGTH = int(os.environ.get("MAX_BACKDROP_LENGTH", "4500"))
CHROMEDRIVER_BINARY = (
    os.environ.get("CHROMEDRIVER_BINARY")
    or shutil.which("chromedriver")
    or "/usr/bin/chromedriver"
)
CHROME_BINARY = (
    os.environ.get("CHROME_BINARY")
    or shutil.which("chromium")
    or shutil.which("chromium-browser")
    or shutil.which("google-chrome")
    or "/usr/bin/chromium"
)
REPORT_COOLDOWN_SECONDS = float(os.environ.get("REPORT_COOLDOWN_SECONDS", "1"))
BOT_WORKERS = max(1, int(os.environ.get("BOT_WORKERS", "4")))
REVIEW_QUEUE_SIZE = max(BOT_WORKERS, int(os.environ.get("REVIEW_QUEUE_SIZE", "128")))

app = Flask(__name__)
# Waitress leaves Flask's logger at WARNING; keep report/review activity visible.
app.logger.setLevel(logging.INFO)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

_db_init_lock = threading.Lock()
_review_queue = queue.Queue(maxsize=REVIEW_QUEUE_SIZE)
_report_lock = threading.Lock()
_last_report = {}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA busy_timeout=10000")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db():
    with _db_init_lock:
        db = sqlite3.connect(DB_PATH, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=10000")
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                is_admin INTEGER NOT NULL DEFAULT 0,
                pixel_key TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL DEFAULT '',
                headline TEXT NOT NULL DEFAULT '',
                bio TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '',
                website TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT '',
                profile_backdrop TEXT NOT NULL DEFAULT 'linear-gradient(135deg, #eef2ef, #f7f4ed)',
                accent_color TEXT NOT NULL DEFAULT '#2c5144',
                corner_style TEXT NOT NULL DEFAULT 'soft',
                workspace_id TEXT NOT NULL DEFAULT '',
                is_public INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                url TEXT NOT NULL DEFAULT '',
                tag TEXT NOT NULL DEFAULT '',
                sort_order INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pixel_key TEXT NOT NULL,
                marker TEXT NOT NULL,
                created_at TEXT NOT NULL,
                user_agent TEXT
            );
            """
        )

        existing = db.execute(
            "SELECT id FROM users WHERE username = ?", (ADMIN_USERNAME,)
        ).fetchone()
        if not existing:
            db.execute(
                """
                INSERT INTO users(
                    username, password, is_admin, pixel_key,
                    display_name, headline, bio, location, website, created_at, workspace_id, is_public
                ) VALUES (?, ?, 1, ?, 'Folio Trust & Safety', 'Internal review account', '', '', '', ?, 'staff', 0)
                """,
                (
                    ADMIN_USERNAME,
                    generate_password_hash(ADMIN_PASSWORD),
                    secrets.token_urlsafe(18),
                    utc_now(),
                ),
            )
        else:
            db.execute(
                "UPDATE users SET password = ?, is_admin = 1, workspace_id = 'staff', is_public = 0 WHERE username = ?",
                (generate_password_hash(ADMIN_PASSWORD), ADMIN_USERNAME),
            )

        seed_profiles = [
            (
                "maya_chen",
                "Maya Chen",
                "Product designer shaping calm, useful software.",
                "I design interfaces and systems for early-stage teams, with a focus on accessibility, research and thoughtful interaction design.",
                "Singapore",
                "https://example.com/maya",
                [
                    (
                        "Pulse",
                        "A lightweight wellbeing check-in concept for distributed teams.",
                        "https://example.com/pulse",
                        "Product design",
                    ),
                    (
                        "Wayfinding study",
                        "Research and prototype work for a complex public-service journey.",
                        "https://example.com/wayfinding",
                        "Research",
                    ),
                ],
            ),
            (
                "leo_wong",
                "Leo Wong",
                "Independent illustrator and visual storyteller.",
                "Editorial illustration, identity systems and small experiments made between client projects.",
                "Hong Kong",
                "https://example.com/leo",
                [
                    (
                        "Night Bus",
                        "A personal illustration series about late-city routines.",
                        "https://example.com/night-bus",
                        "Illustration",
                    ),
                    (
                        "Field Notes",
                        "A compact identity and packaging system for a stationery label.",
                        "https://example.com/field-notes",
                        "Branding",
                    ),
                ],
            ),
            (
                "noor_s",
                "Noor S.",
                "Frontend engineer building fast, accessible web experiences.",
                "I work across design systems, performance and frontend architecture. I also write short notes about browser behavior and UI engineering.",
                "Kuala Lumpur",
                "https://example.com/noor",
                [
                    (
                        "Atlas UI",
                        "A component library for internal operational products.",
                        "https://example.com/atlas",
                        "Engineering",
                    ),
                    (
                        "Perf Budget",
                        "A tiny open-source dashboard for tracking page-weight regressions.",
                        "https://example.com/perf",
                        "Open source",
                    ),
                ],
            ),
            (
                "ana_rivera",
                "Ana Rivera",
                "Photographer documenting food, people and place.",
                "Available for editorial and hospitality commissions across Southeast Asia.",
                "Bangkok",
                "https://example.com/ana",
                [
                    (
                        "After Service",
                        "Portraits of restaurant teams photographed after closing.",
                        "https://example.com/service",
                        "Photography",
                    ),
                    (
                        "Market Mornings",
                        "A documentary series from neighborhood wet markets.",
                        "https://example.com/markets",
                        "Editorial",
                    ),
                ],
            ),
            (
                "devon_k",
                "Devon K.",
                "Brand strategist helping technical products sound human.",
                "Positioning, messaging and launch systems for small software teams.",
                "Remote",
                "https://example.com/devon",
                [
                    (
                        "Northstar launch",
                        "Messaging system for a privacy-focused infrastructure product.",
                        "https://example.com/northstar",
                        "Strategy",
                    ),
                ],
            ),
            (
                "sora_tan",
                "Sora Tan",
                "Motion designer exploring type, rhythm and interface movement.",
                "Selected experiments, client work and process notes from motion and interactive projects.",
                "Tokyo",
                "https://example.com/sora",
                [
                    (
                        "Kinetic Type 08",
                        "A short study in responsive typography and tempo.",
                        "https://example.com/kinetic",
                        "Motion",
                    ),
                    (
                        "Launch sequence",
                        "Product motion system for a collaborative workspace.",
                        "https://example.com/launch",
                        "UI motion",
                    ),
                ],
            ),
        ]

        for (
            username,
            display_name,
            headline,
            bio,
            location,
            website,
            projects,
        ) in seed_profiles:
            found = db.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if found:
                user_id = found["id"]
            else:
                cur = db.execute(
                    """
                    INSERT INTO users(
                        username, password, is_admin, pixel_key,
                        display_name, headline, bio, location, website, created_at, workspace_id, is_public
                    ) VALUES (?, ?, 0, ?, ?, ?, ?, ?, ?, ?, '', 1)
                    """,
                    (
                        username,
                        generate_password_hash(secrets.token_urlsafe(32)),
                        secrets.token_urlsafe(18),
                        display_name,
                        headline,
                        bio,
                        location,
                        website,
                        utc_now(),
                    ),
                )
                user_id = cur.lastrowid

            db.execute(
                "UPDATE users SET is_public = 1, workspace_id = '' WHERE id = ?",
                (user_id,),
            )
            count = db.execute(
                "SELECT COUNT(*) FROM projects WHERE user_id = ?", (user_id,)
            ).fetchone()[0]
            if count == 0:
                for order, (title, description, url, tag) in enumerate(projects):
                    db.execute(
                        "INSERT INTO projects(user_id, title, description, url, tag, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                        (user_id, title, description, url, tag, order),
                    )

        db.commit()
        db.close()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("username"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)

    return wrapper


def current_user():
    username = session.get("username")
    if not username:
        return None
    return (
        get_db()
        .execute(
            """
        SELECT id, username, is_admin, pixel_key, workspace_id, is_public,
               profile_backdrop, accent_color, corner_style,
               display_name, headline, bio, location, website, created_at
        FROM users WHERE username = ?
        """,
            (username,),
        )
        .fetchone()
    )


def profile_projects(user_id):
    return (
        get_db()
        .execute(
            "SELECT id, title, description, url, tag FROM projects WHERE user_id = ? ORDER BY sort_order, id",
            (user_id,),
        )
        .fetchall()
    )


@app.after_request
def set_security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'none'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; connect-src 'self'; "
        "object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'self'"
    )
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    return resp


@app.route("/healthz")
def healthz():
    try:
        get_db().execute("SELECT 1").fetchone()
        return {
            "status": "ok",
            "database": "ok",
            "review_queue": _review_queue.qsize(),
            "review_workers": BOT_WORKERS,
        }, 200
    except Exception as exc:
        app.logger.exception("Health check failed: %s", exc)
        return {"status": "error", "database": "error"}, 500


@app.route("/")
def index():
    featured = (
        get_db()
        .execute(
            """
        SELECT username, display_name, headline, location
        FROM users WHERE is_admin = 0 AND username IN ('maya_chen','noor_s','ana_rivera')
        ORDER BY username
        """
        )
        .fetchall()
    )
    return render_template("index.html", user=current_user(), featured=featured)


@app.route("/discover")
def discover():
    q = request.args.get("q", "").strip()[:80]
    if q:
        like = f"%{q}%"
        profiles = (
            get_db()
            .execute(
                """
            SELECT username, display_name, headline, bio, location
            FROM users
            WHERE is_admin = 0 AND is_public = 1
              AND (username LIKE ? OR display_name LIKE ? OR headline LIKE ? OR bio LIKE ? OR location LIKE ?)
            ORDER BY id DESC
            LIMIT 36
            """,
                (like, like, like, like, like),
            )
            .fetchall()
        )
    else:
        profiles = (
            get_db()
            .execute(
                """
            SELECT username, display_name, headline, bio, location
            FROM users WHERE is_admin = 0 AND is_public = 1
            ORDER BY CASE username
              WHEN 'maya_chen' THEN 1 WHEN 'noor_s' THEN 2 WHEN 'ana_rivera' THEN 3 ELSE 10 END, id DESC
            LIMIT 36
            """
            )
            .fetchall()
        )
    return render_template("discover.html", profiles=profiles, q=q)


@app.route("/help")
def help_center():
    return render_template("help.html")


@app.route("/help/profile-reviews")
def profile_review_help():
    return render_template("profile_review_help.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not (3 <= len(username) <= 24) or not username.replace("_", "").isalnum():
            flash(
                "Username must be 3-24 characters and contain only letters, numbers, or underscores.",
                "error",
            )
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return render_template("register.html")
        if username == ADMIN_USERNAME:
            flash("That username is reserved.", "error")
            return render_template("register.html")

        try:
            get_db().execute(
                """
                INSERT INTO users(
                    username, password, is_admin, pixel_key,
                    display_name, headline, bio, location, website, created_at, workspace_id, is_public
                ) VALUES (?, ?, 0, ?, ?, '', '', '', '', ?, ?, 0)
                """,
                (
                    username,
                    generate_password_hash(password),
                    secrets.token_urlsafe(18),
                    username,
                    utc_now(),
                    secrets.token_urlsafe(18),
                ),
            )
            get_db().commit()
        except sqlite3.IntegrityError:
            flash("Username already exists.", "error")
            return render_template("register.html")

        session.clear()
        session["username"] = username
        flash(
            "Welcome to Folio. Start by adding a few details to your page.", "success"
        )
        return redirect(url_for("profile_settings"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = (
            get_db()
            .execute(
                "SELECT username, password FROM users WHERE username = ?", (username,)
            )
            .fetchone()
        )
        if not user or not check_password_hash(user["password"], password):
            flash("We couldn't sign you in with those details.", "error")
            return render_template("login.html")

        session.clear()
        session["username"] = username
        next_path = request.args.get("next", "")
        if not next_path.startswith("/") or next_path.startswith("//"):
            next_path = url_for("dashboard")
        return redirect(next_path)

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    project_count = (
        get_db()
        .execute("SELECT COUNT(*) FROM projects WHERE user_id = ?", (user["id"],))
        .fetchone()[0]
    )
    view_count = (
        get_db()
        .execute(
            "SELECT COUNT(*) FROM events WHERE pixel_key = ?", (user["pixel_key"],)
        )
        .fetchone()[0]
    )
    recent_events = (
        get_db()
        .execute(
            "SELECT marker, created_at FROM events WHERE pixel_key = ? ORDER BY id DESC LIMIT 5",
            (user["pixel_key"],),
        )
        .fetchall()
    )
    completion = sum(
        bool(user[field])
        for field in ("display_name", "headline", "bio", "location", "website")
    )
    completion_percent = int((completion / 5) * 100)
    return render_template(
        "dashboard.html",
        user=user,
        project_count=project_count,
        view_count=view_count,
        recent_events=recent_events,
        completion_percent=completion_percent,
    )


@app.route("/settings/profile", methods=["GET", "POST"])
@login_required
def profile_settings():
    user = current_user()
    if request.method == "POST":
        display_name = request.form.get("display_name", "").strip()[:60]
        headline = request.form.get("headline", "").strip()[:120]
        bio = request.form.get("bio", "").strip()[:600]
        location = request.form.get("location", "").strip()[:80]
        website = request.form.get("website", "").strip()[:200]
        if website:
            parsed = urlparse(website)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                flash("Website must be a valid http:// or https:// URL.", "error")
                return render_template("profile_settings.html", user=user)
        get_db().execute(
            "UPDATE users SET display_name = ?, headline = ?, bio = ?, location = ?, website = ? WHERE id = ?",
            (
                display_name or user["username"],
                headline,
                bio,
                location,
                website,
                user["id"],
            ),
        )
        get_db().commit()
        flash("Profile details saved.", "success")
        return redirect(url_for("profile_settings"))
    return render_template("profile_settings.html", user=user)


@app.route("/settings/projects", methods=["GET", "POST"])
@login_required
def project_settings():
    user = current_user()
    if request.method == "POST":
        title = request.form.get("title", "").strip()[:80]
        description = request.form.get("description", "").strip()[:300]
        tag = request.form.get("tag", "").strip()[:40]
        url = request.form.get("url", "").strip()[:200]
        if not title:
            flash("Project title is required.", "error")
        else:
            if url:
                parsed = urlparse(url)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    flash(
                        "Project link must be a valid http:// or https:// URL.", "error"
                    )
                    return render_template(
                        "projects.html",
                        user=user,
                        projects=profile_projects(user["id"]),
                    )
            count = (
                get_db()
                .execute(
                    "SELECT COUNT(*) FROM projects WHERE user_id = ?", (user["id"],)
                )
                .fetchone()[0]
            )
            if count >= 6:
                flash("You can add up to six projects.", "error")
            else:
                get_db().execute(
                    "INSERT INTO projects(user_id, title, description, url, tag, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                    (user["id"], title, description, url, tag, count),
                )
                get_db().commit()
                flash("Project added.", "success")
                return redirect(url_for("project_settings"))
    return render_template(
        "projects.html", user=user, projects=profile_projects(user["id"])
    )


@app.route("/settings/projects/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id):
    user = current_user()
    get_db().execute(
        "DELETE FROM projects WHERE id = ? AND user_id = ?", (project_id, user["id"])
    )
    get_db().commit()
    flash("Project removed.", "success")
    return redirect(url_for("project_settings"))


@app.route("/settings/appearance", methods=["GET", "POST"])
@login_required
def appearance_settings():
    user = current_user()
    if request.method == "POST":
        accent_color = request.form.get("accent_color", "#2c5144").strip()
        corner_style = request.form.get("corner_style", "soft").strip()
        backdrop = request.form.get("backdrop", "").strip()

        if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent_color):
            flash("Accent color must be a six-digit hex color.", "error")
            return render_template("appearance.html", user=user)
        if corner_style not in {"compact", "soft", "rounded"}:
            flash("Choose one of the available corner styles.", "error")
            return render_template("appearance.html", user=user)
        if len(backdrop) > MAX_BACKDROP_LENGTH:
            flash(
                f"Profile backdrop is limited to {MAX_BACKDROP_LENGTH} characters.",
                "error",
            )
            return render_template("appearance.html", user=user)
        if "<" in backdrop or ">" in backdrop:
            flash("Backdrop values cannot contain HTML markup.", "error")
            return render_template("appearance.html", user=user)

        if not backdrop:
            backdrop = "linear-gradient(135deg, #eef2ef, #f7f4ed)"

        get_db().execute(
            "UPDATE users SET profile_backdrop = ?, accent_color = ?, corner_style = ? WHERE id = ?",
            (backdrop, accent_color.lower(), corner_style, user["id"]),
        )
        get_db().commit()
        flash("Branding saved.", "success")
        return redirect(url_for("appearance_settings"))
    return render_template("appearance.html", user=user)


@app.route("/settings/account", methods=["GET", "POST"])
@login_required
def account_settings():
    user = current_user()
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        record = (
            get_db()
            .execute("SELECT password FROM users WHERE id = ?", (user["id"],))
            .fetchone()
        )
        if not check_password_hash(record["password"], current_password):
            flash("Current password is incorrect.", "error")
        elif len(new_password) < 8:
            flash("New password must be at least 8 characters.", "error")
        else:
            get_db().execute(
                "UPDATE users SET password = ? WHERE id = ?",
                (generate_password_hash(new_password), user["id"]),
            )
            get_db().commit()
            flash("Password updated.", "success")
    return render_template("account.html", user=user)


@app.route("/insights")
@login_required
def insights():
    user = current_user()
    events = (
        get_db()
        .execute(
            """
        SELECT marker, created_at, user_agent
        FROM events WHERE pixel_key = ?
        ORDER BY id DESC LIMIT 100
        """,
            (user["pixel_key"],),
        )
        .fetchall()
    )
    total = (
        get_db()
        .execute(
            "SELECT COUNT(*) FROM events WHERE pixel_key = ?", (user["pixel_key"],)
        )
        .fetchone()[0]
    )
    return render_template("insights.html", user=user, events=events, total=total)


@app.route("/profile/<username>")
def profile(username):
    profile_user = (
        get_db()
        .execute(
            """
        SELECT id, username, display_name, headline, bio, location, website,
               profile_backdrop, accent_color, corner_style, workspace_id, is_public
        FROM users WHERE username = ? AND is_admin = 0
        """,
            (username,),
        )
        .fetchone()
    )
    if not profile_user:
        abort(404)

    viewer = current_user()
    staff_view = bool(viewer and viewer["is_admin"])

    # Seeded showcase profiles are public. Player-created profiles are scoped to the
    # creator's workspace so teams sharing one Folio instance cannot inspect each
    # other's stored branding/payloads by guessing usernames. Staff can still render
    # any profile for the review workflow.
    same_workspace = bool(
        viewer
        and profile_user["workspace_id"]
        and viewer["workspace_id"] == profile_user["workspace_id"]
    )
    if not profile_user["is_public"] and not staff_view and not same_workspace:
        abort(404)

    projects = profile_projects(profile_user["id"])

    return render_template(
        "profile.html",
        profile_user=profile_user,
        projects=projects,
        staff_view=staff_view,
        review_signature=REVIEW_SIGNATURE if staff_view else None,
    )


def create_review_driver():
    options = Options()
    options.binary_location = CHROME_BINARY
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1365,900")
    service = Service(executable_path=CHROMEDRIVER_BINARY)
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(12)
    return driver


def run_admin_bot(driver, username):
    # Re-authenticate for every job. Workers reuse the Chromium process for throughput,
    # while a fresh login step prevents one malicious profile from leaving a worker in
    # a logged-out/broken session for the next team.
    driver.get(f"{APP_BASE_URL}/login")
    driver.find_element(By.NAME, "username").send_keys(ADMIN_USERNAME)
    driver.find_element(By.NAME, "password").send_keys(ADMIN_PASSWORD)
    # Scope to the login card: while the previous job's session is still live,
    # the topbar's "Log out" button is the first submit button on the page.
    driver.find_element(By.CSS_SELECTOR, ".auth-card button[type='submit']").click()
    # Wait for the post-login redirect; navigating away earlier can abort the
    # login POST, so the profile would render without the staff session.
    WebDriverWait(driver, 10).until(lambda d: "/login" not in d.current_url)
    driver.get(f"{APP_BASE_URL}/profile/{quote(username, safe='')}")
    driver.find_element(By.CSS_SELECTOR, "[data-verification]")
    time.sleep(BOT_DWELL_SECONDS)


def review_worker(worker_id):
    driver = None
    while True:
        username = _review_queue.get()
        try:
            app.logger.info("Review worker %s processing %s", worker_id, username)
            if driver is None:
                driver = create_review_driver()
            run_admin_bot(driver, username)
        except Exception as exc:
            app.logger.exception(
                "Review worker %s failed for %s: %s", worker_id, username, exc
            )
            if driver is not None:
                try:
                    driver.quit()
                except Exception:
                    pass
                driver = None
        finally:
            _review_queue.task_done()


def start_review_workers():
    for worker_id in range(1, BOT_WORKERS + 1):
        thread = threading.Thread(
            target=review_worker,
            args=(worker_id,),
            name=f"folio-review-{worker_id}",
            daemon=True,
        )
        thread.start()


@app.route("/profile/<username>/report", methods=["POST"])
@login_required
def report(username):
    viewer = current_user()
    target = (
        get_db()
        .execute(
            "SELECT username, workspace_id, is_public FROM users WHERE username = ? AND is_admin = 0",
            (username,),
        )
        .fetchone()
    )
    if not target:
        abort(404)

    # Private challenge profiles can only be reported from the same workspace. This
    # prevents one team from using the staff bot as an indirect oracle against another
    # team's saved payload. Public seeded creator profiles remain reportable.
    if not target["is_public"]:
        if (
            not viewer
            or not target["workspace_id"]
            or viewer["workspace_id"] != target["workspace_id"]
        ):
            abort(404)

    reason = request.form.get("reason", "other")[:40]
    now = time.monotonic()
    with _report_lock:
        last = _last_report.get(username, 0.0)
        if now - last < REPORT_COOLDOWN_SECONDS:
            flash(
                "This profile was reported recently. Please try again in a moment.",
                "error",
            )
            return redirect(url_for("profile", username=username))
        _last_report[username] = now

    try:
        _review_queue.put_nowait(username)
    except queue.Full:
        flash("The review queue is busy right now. Please try again shortly.", "error")
        return redirect(url_for("profile", username=username))

    app.logger.info(
        "Profile report queued: target=%s reason=%s queue_depth=%s",
        username,
        reason,
        _review_queue.qsize(),
    )
    flash("Thanks. Your report has been submitted for review.", "success")
    return redirect(url_for("profile", username=username))


TRANSPARENT_GIF = bytes.fromhex(
    "47494638396101000100800000ffffff00000021f90401000000002c00000000010001000002024401003b"
)


@app.route("/media/pixel/<pixel_key>/<path:marker>.gif")
def tracking_pixel(pixel_key, marker):
    owner = (
        get_db()
        .execute("SELECT id FROM users WHERE pixel_key = ?", (pixel_key,))
        .fetchone()
    )
    if not owner:
        abort(404)

    marker = marker[:200]
    get_db().execute(
        "INSERT INTO events(pixel_key, marker, created_at, user_agent) VALUES (?, ?, ?, ?)",
        (pixel_key, marker, utc_now(), request.headers.get("User-Agent", "")[:300]),
    )
    get_db().commit()

    response = Response(TRANSPARENT_GIF, mimetype="image/gif")
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


@app.route("/insights/clear", methods=["POST"])
@login_required
def clear_insights():
    user = current_user()
    get_db().execute("DELETE FROM events WHERE pixel_key = ?", (user["pixel_key"],))
    get_db().commit()
    flash("Campaign activity cleared.", "success")
    return redirect(url_for("insights"))


@app.errorhandler(404)
def not_found(_exc):
    return render_template(
        "error.html",
        title="Page not found",
        message="The page you're looking for doesn't exist or may have moved.",
    ), 404


@app.errorhandler(413)
def too_large(_exc):
    return render_template(
        "error.html",
        title="Request too large",
        message="That update is larger than Folio can accept.",
    ), 413


init_db()
start_review_workers()

if __name__ == "__main__":
    app.logger.warning(
        "Folio starting: db=%s chrome=%s chromedriver=%s base_url=%s bot_workers=%s",
        DB_PATH,
        CHROME_BINARY,
        CHROMEDRIVER_BINARY,
        APP_BASE_URL,
        BOT_WORKERS,
    )
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
