import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import database
import jwt
from flask import abort, jsonify, make_response, request

APP_ROOT = Path(__file__).resolve().parent
CONTAINER_ROOT = Path("/app")
DEFAULT_KEY_DIR = (
    str(CONTAINER_ROOT / "keys") if CONTAINER_ROOT.exists() else str(APP_ROOT / "keys")
)
AUDIENCE = "byteexpress"
# The kid of the legitimate customer signing key. It is a path (under the key
# directory) ending in .key, exactly like a carrier integration's signing
# reference (integrations/<id>/<name>.key) -- so a player who decodes their own
# token can see what shape a valid kid takes.
CUSTOMER_KID = "authentication/v1/customer.key"


class KidNotFound(Exception):
    """Raised when a kid resolves to an allowed .key path that does not exist.

    Carries the (relative) kid so the caller can report which key was missing.
    Only raised for paths that already passed the .key + containment checks, so
    it never confirms a traversal attempt.
    """

    def __init__(self, kid: str):
        self.kid = kid
        super().__init__(kid)


def key_dir() -> Path:
    return Path(os.environ.get("BYTEEXPRESS_KEY_DIR", DEFAULT_KEY_DIR)).resolve()


def _is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def _read_key_for_kid(kid) -> str:
    # The kid is a relative path under the key directory and must name a .key
    # file. Customer tokens use authentication/v1/customer.key; carrier
    # integrations use integrations/<id>/<name>.key. The value is used verbatim
    # -- no suffix is stripped or appended. Requiring the .key suffix keeps kid
    # from naming other files in the key directory (e.g. .gitkeep).
    kid = str(kid)
    if not kid.endswith(".key"):
        raise ValueError("kid must reference a .key file")
    path = (key_dir() / kid).resolve()
    if not _is_relative_to(path, key_dir()):
        raise ValueError("key path outside allowed directories")
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except FileNotFoundError:
        raise KidNotFound(kid)


def issue_token(username: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username.lower(),
        "aud": AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    key = _read_key_for_kid(CUSTOMER_KID)
    return jwt.encode(
        payload, key, algorithm="HS256", headers={"kid": CUSTOMER_KID, "typ": "JWT"}
    )


def verify_token(token: str) -> dict | None:
    try:
        header = jwt.get_unverified_header(token)
        kid = header["kid"]
        key = _read_key_for_kid(kid)
        return jwt.decode(
            token,
            key,
            algorithms=["HS256"],
            audience=AUDIENCE,
            options={"require": ["sub", "aud", "iat", "exp"]},
        )
    except KidNotFound:
        # Let a missing (but well-formed and in-bounds) kid propagate so the
        # caller can report it; every other failure stays opaque.
        raise
    except Exception:
        return None


def require_user() -> dict:
    try:
        payload = verify_token(request.cookies.get("token", ""))
    except KidNotFound as exc:
        message = f"KID {exc.kid} not found"
        if request.path.startswith("/api/"):
            abort(make_response(jsonify({"error": message}), 401))
        abort(make_response(message, 401))
    if payload is None:
        abort(401)
    return payload


def require_staff() -> dict:
    payload = require_user()
    row = database.get_user(str(payload.get("sub", "")).lower())
    if row is None or not bool(row["is_staff"]):
        abort(make_response("You don't work here.", 403))
    return payload


def require_customer() -> dict:
    payload = require_user()
    # Carrier keys remain valid for the staff-token challenge, but must not
    # grant access to other customers' accounts on a shared instance.
    if jwt.get_unverified_header(request.cookies["token"]).get("kid") != CUSTOMER_KID:
        abort(make_response("Customer token required.", 403))
    row = database.get_user(str(payload.get("sub", "")).lower())
    if row is None:
        abort(401)
    if bool(row["is_staff"]):
        abort(make_response("Staff accounts cannot manage integrations.", 403))
    return payload
