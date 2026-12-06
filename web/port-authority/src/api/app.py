from wsgi_runtime import serve_app
import hashlib
import hmac
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests
from flask import Flask, Response, jsonify, request
from upstream_runtime import fetch_bounded


app = Flask(__name__)
PORT = int(os.environ.get("PORT", "9000"))

JOB_ROOT = Path(os.environ.get("JOB_ROOT", "/var/lib/port-authority/jobs"))
MANIFEST_SIGNING_KEY = os.environ["MANIFEST_SIGNING_KEY"]
MAX_MANIFEST_BYTES = 4096
MAX_JOB_DIRECTORIES = 2048
JOB_RETENTION_SECONDS = 6 * 60 * 60
JOB_LOCK = threading.Lock()
NAME_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
PROFILE_RE = re.compile(r"^[A-Za-z0-9_.%:-]{1,220}$")
STAGED_PATH_RE = re.compile(r"/uploads/[0-9a-f]{16}\.json")
STAGE_NONCE_RE = re.compile(r"[0-9a-f]{32}")
JOB_ID_RE = re.compile(r"[0-9a-f]{12}")
TRACE_RE = re.compile(r"dock-[0-9]{8}-[0-9a-f]{8}")


class ManifestError(ValueError):
    pass


def job_dir(job_id: str) -> Path:
    return JOB_ROOT / job_id


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    tmp.replace(path)


def prune_jobs() -> bool:
    now = time.time()
    total = 0
    terminal: list[tuple[float, Path]] = []
    for path in JOB_ROOT.iterdir():
        if path.is_dir() and re.fullmatch(r"\.pending-[0-9a-f]{32}", path.name):
            # Only our unpublished, abandoned staging directories can match.
            if now - path.stat().st_mtime > 10 * 60:
                shutil.rmtree(path, ignore_errors=True)
            continue
        if not path.is_dir() or not JOB_ID_RE.fullmatch(path.name):
            continue
        total += 1
        status_path = path / "status.json"
        try:
            status = (
                read_json(status_path).get("status") if status_path.exists() else None
            )
            modified = (
                status_path.stat().st_mtime
                if status_path.exists()
                else path.stat().st_mtime
            )
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        if status in {"complete", "failed"}:
            terminal.append((modified, path))

    for modified, path in sorted(terminal):
        if now - modified > JOB_RETENTION_SECONDS:
            shutil.rmtree(path, ignore_errors=True)
            total -= 1
    return total < MAX_JOB_DIRECTORIES


def canonical_payload(cargo: str, destination: str, profile: str, nonce: str) -> bytes:
    body = {
        "cargo": cargo,
        "destination": destination,
        "profile": profile,
        "nonce": nonce,
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def expected_stage_token(cargo: str, destination: str, profile: str, nonce: str) -> str:
    return hmac.new(
        MANIFEST_SIGNING_KEY.encode("utf-8"),
        canonical_payload(cargo, destination, profile, nonce),
        hashlib.sha256,
    ).hexdigest()


def fetch_manifest(src: str) -> dict:
    parsed = urlparse(src)
    try:
        valid_origin = (
            parsed.scheme == "http"
            and parsed.hostname == "web"
            and parsed.port == 8080
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
            and STAGED_PATH_RE.fullmatch(parsed.path)
        )
    except ValueError:
        valid_origin = False
    if not valid_origin:
        raise ManifestError("manifest source must be a staging-desk upload")

    try:
        status, _, body = fetch_bounded(src, MAX_MANIFEST_BYTES + 1)
    except requests.RequestException as exc:
        raise ManifestError(f"manifest source fetch failed: {exc}") from exc

    if status != 200:
        raise ManifestError(f"manifest source returned HTTP {status}")

    if len(body) > MAX_MANIFEST_BYTES:
        raise ManifestError("manifest source is too large")

    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestError("manifest source did not contain valid UTF-8 JSON") from exc

    if not isinstance(data, dict):
        raise ManifestError("manifest must be a JSON object")
    return data


def validate_manifest(data: dict) -> dict:
    cargo = str(data.get("cargo", ""))[:80]
    destination = str(data.get("destination", ""))[:80]
    supplied_profile = str(data.get("profile", ""))[:240]
    staged_by = str(data.get("_staged_by", ""))
    supplied_token = str(data.get("_stage_token", ""))
    stage_nonce = str(data.get("_stage_nonce", ""))

    if staged_by != "manifest-desk":
        raise ManifestError("manifest is not from the staging desk")
    if not cargo or not NAME_RE.fullmatch(cargo):
        raise ManifestError("cargo failed manifest-name policy")
    if not destination or not NAME_RE.fullmatch(destination):
        raise ManifestError("destination failed manifest-name policy")
    if not supplied_profile:
        raise ManifestError("profile failed canonical-name policy")
    if not STAGE_NONCE_RE.fullmatch(stage_nonce) or not hmac.compare_digest(
        supplied_token,
        expected_stage_token(cargo, destination, supplied_profile, stage_nonce),
    ):
        raise ManifestError("manifest staging token is invalid")

    # Importer compatibility shim: the staging desk signs the submitted profile
    # representation, then the internal importer resolves one percent-encoding
    # layer before queueing the job. Raw traversal and single-encoded traversal
    # are blocked here; double-encoded profile names can survive in stored form
    # and are decoded again by the legacy worker.
    stored_profile = unquote(supplied_profile)

    if not PROFILE_RE.fullmatch(stored_profile):
        raise ManifestError("profile failed canonical-name policy")
    if ".." in stored_profile or "/" in stored_profile or "\\" in stored_profile:
        raise ManifestError("profile failed canonical-name policy")

    return {"cargo": cargo, "destination": destination, "profile": stored_profile}


@app.before_request
def ensure_dirs() -> None:
    JOB_ROOT.mkdir(parents=True, exist_ok=True)


@app.get("/health")
def health():
    with JOB_LOCK:
        prune_jobs()
    return Response("cargo-api-ok\n", mimetype="text/plain")


@app.get("/v1/info")
def info():
    return jsonify(
        {
            "service": "port-authority-internal-api",
            "version": "2026.06-migration",
            "status": "manifest-imports-enabled",
            "links": {
                "health": "/health",
                "manifest_import": "/v1/import?src=<manifest-url>",
                "legacy_manifest_import": "/v0/import?src=<manifest-url> (retired)",
                "job_status": "/v1/jobs/<job_id>",
                "job_events": "/v1/jobs/<job_id>/events?trace=<job-trace>",
            },
            "notes": [
                "imports accept staged manifest resources by URL",
                "renderer diagnostics are keyed by job trace",
            ],
        }
    )


@app.get("/v0/import")
def legacy_import():
    return jsonify(
        {
            "error": "legacy import retired",
            "current": "/v1/import",
            "job_created": False,
        }
    ), 410


@app.get("/v1/import")
@app.get("/v1/imports")
def import_manifest():
    src = request.args.get("src", "")
    try:
        manifest = validate_manifest(fetch_manifest(src))
    except ManifestError as exc:
        return jsonify({"error": str(exc)}), 400

    job_id = uuid.uuid4().hex[:12]
    trace = f"dock-{time.strftime('%Y%m%d', time.gmtime())}-{uuid.uuid4().hex[:8]}"
    path = job_dir(job_id)
    manifest.update(
        {
            "job_id": job_id,
            "trace": trace,
            "source": src,
            "created_at": int(time.time()),
            "status": "queued",
        }
    )
    # Publish a complete directory in one rename. The worker ignores .pending-*.
    with JOB_LOCK:
        if not prune_jobs():
            return (
                jsonify({"error": "render queue is at capacity; retry later"}),
                503,
                {"Retry-After": "10"},
            )
        pending = JOB_ROOT / f".pending-{uuid.uuid4().hex}"
        try:
            pending.mkdir()
            write_json(pending / "manifest.json", manifest)
            write_json(
                pending / "status.json",
                {"job_id": job_id, "trace": trace, "status": "queued"},
            )
            pending.rename(path)
        except OSError:
            shutil.rmtree(pending, ignore_errors=True)
            return jsonify({"error": "render storage unavailable; retry later"}), 503

    return jsonify(
        {
            "job_id": job_id,
            "trace": trace,
            "status": "queued",
            "status_url": f"/v1/jobs/{job_id}",
        }
    ), 202


@app.get("/v1/jobs/<job_id>")
def get_job(job_id):
    path = job_dir(job_id)
    if not JOB_ID_RE.fullmatch(job_id) or not path.exists():
        return jsonify({"error": "job not found"}), 404

    status_path = path / "status.json"
    with JOB_LOCK:
        try:
            saved = read_json(status_path)
        except FileNotFoundError:
            return jsonify({"error": "job not found"}), 404
    status = {"job_id": job_id, "status": saved.get("status", "unknown")}
    if "renderer_exit" in saved:
        status["renderer_exit"] = saved["renderer_exit"]
    if (path / "label.txt").exists():
        status["label_url"] = f"/v1/jobs/{job_id}/label"
    if (path / "worker.log").exists():
        status["events_ready"] = True
    return jsonify(status)


@app.get("/v1/jobs/<job_id>/label")
def get_label(job_id):
    path = job_dir(job_id) / "label.txt"
    if not JOB_ID_RE.fullmatch(job_id) or not path.exists():
        return Response("label not found\n", status=404, mimetype="text/plain")
    with JOB_LOCK:
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return Response("label not found\n", status=404, mimetype="text/plain")
    return Response(body, mimetype="text/plain")


@app.get("/v1/jobs/<job_id>/events")
def get_events(job_id):
    path = job_dir(job_id)
    if not JOB_ID_RE.fullmatch(job_id) or not path.exists():
        return Response("job not found\n", status=404, mimetype="text/plain")

    trace = request.args.get("trace", "")
    status_path = path / "status.json"
    with JOB_LOCK:
        try:
            status = read_json(status_path)
        except FileNotFoundError:
            return Response("job not found\n", status=404, mimetype="text/plain")
    expected_trace = status.get("trace", "")
    if not TRACE_RE.fullmatch(trace) or trace != expected_trace:
        return Response("trace required\n", status=403, mimetype="text/plain")

    log_path = path / "worker.log"
    if not log_path.exists():
        return Response("events not ready\n", status=404, mimetype="text/plain")
    with JOB_LOCK:
        try:
            body = log_path.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return Response("events not ready\n", status=404, mimetype="text/plain")
    return Response(body, mimetype="text/plain")


if __name__ == "__main__":
    JOB_ROOT.mkdir(parents=True, exist_ok=True)
    serve_app(app, PORT)
