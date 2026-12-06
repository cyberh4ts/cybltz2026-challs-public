import json
import os
import re
import secrets
import subprocess
import time
import uuid
from pathlib import Path


JOB_ROOT = Path(os.environ.get("JOB_ROOT", "/var/lib/port-authority/jobs"))
RENDERER = os.environ.get("RENDERER", "/usr/local/bin/label_renderer")
JOB_ID_RE = re.compile(r"[0-9a-f]{12}")


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    tmp.replace(path)


def initialize_secret() -> Path:
    flag = os.environ.pop("FLAG")
    clearance_dir = Path(f"/run/secrets/clearance/{secrets.token_hex(8)}")
    secret_path = clearance_dir / f"token-{secrets.token_hex(8)}"
    retired_path = clearance_dir / "token-retired"
    manifest_path = clearance_dir / "manifest"
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    secret_path.write_text(flag + "\n", encoding="utf-8")
    retired_path.write_text("PA-MANIFEST-TRAINING-TOKEN-NOT-FINAL\n", encoding="utf-8")
    manifest_path.write_text(
        "\n".join(
            [
                "PORT-AUTHORITY-CLEARANCE-MANIFEST-v2",
                "status=active",
                "retired_token=PA-MANIFEST-TRAINING-TOKEN-NOT-FINAL",
                f"retired_path={retired_path}",
                f"final_path={secret_path}",
                "note=renderer diagnostics preserve the manifest path, not the cargo token",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return manifest_path


def renderer_env(manifest_path: Path) -> dict[str, str]:
    # Keep the renderer environment intentionally small and deterministic. The
    # manifest path is needed by operations tooling, but the flag value and final
    # token path are removed before the renderer process is spawned.
    return {
        "CLEARANCE_MANIFEST": str(manifest_path),
        "PATH": os.environ.get(
            "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
        ),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "RENDERER_MODE": "legacy-profile-alias",
    }


def process_job(job_path: Path, manifest_path: Path) -> None:
    job_manifest_path = job_path / "manifest.json"
    status_path = job_path / "status.json"
    if not job_manifest_path.exists():
        return

    manifest = read_json(job_manifest_path)
    status = read_json(status_path) if status_path.exists() else {}
    if status.get("status") != "queued":
        return

    write_json(
        status_path,
        {"job_id": manifest["job_id"], "trace": manifest["trace"], "status": "running"},
    )

    # The native renderer, not the worker, performs the second legacy alias decode.
    profile = manifest.get("profile", "standard.label")
    cargo = manifest.get("cargo", "UNDECLARED")
    destination = manifest.get("destination", "HOLDING_BAY")
    output_path = job_path / "label.txt"
    log_path = job_path / "worker.log"

    command = [RENDERER, profile, cargo, destination, str(output_path)]
    result = subprocess.run(
        command,
        text=True,
        capture_output=True,
        timeout=5,
        env=renderer_env(manifest_path),
    )

    log = [
        f"trace={manifest['trace']}",
        f"job_id={manifest['job_id']}",
        f"renderer_profile={profile}",
        f"renderer_exit={result.returncode}",
        "--- stdout ---",
        result.stdout,
        "--- stderr ---",
        result.stderr,
    ]
    log_path.write_text("\n".join(log), encoding="utf-8")

    final_status = "complete" if result.returncode == 0 else "failed"
    write_json(
        status_path,
        {
            "job_id": manifest["job_id"],
            "trace": manifest["trace"],
            "status": final_status,
            "renderer_exit": result.returncode,
        },
    )


def main() -> None:
    JOB_ROOT.mkdir(parents=True, exist_ok=True)
    manifest_path = initialize_secret()
    # A terminated worker may leave an in-flight job marked running. There is
    # only one worker; requeue it on restart instead of leaking an unusable slot.
    for path in JOB_ROOT.iterdir():
        if path.is_dir() and JOB_ID_RE.fullmatch(path.name):
            try:
                status = read_json(path / "status.json")
                if status.get("status") == "running":
                    status["status"] = "queued"
                    write_json(path / "status.json", status)
            except (OSError, ValueError):
                pass

    while True:
        for job_path in sorted(JOB_ROOT.iterdir()):
            if job_path.is_dir() and JOB_ID_RE.fullmatch(job_path.name):
                try:
                    process_job(job_path, manifest_path)
                except FileNotFoundError:
                    # An expired terminal directory may have been collected.
                    continue
                except Exception as exc:
                    (job_path / "worker.log").write_text(
                        f"worker exception: {exc}\n", encoding="utf-8"
                    )
                    status_path = job_path / "status.json"
                    job_id = job_path.name
                    trace = "dock-0000000000000000"
                    try:
                        trace = read_json(job_path / "manifest.json").get(
                            "trace", trace
                        )
                    except Exception:
                        pass
                    write_json(
                        status_path,
                        {"job_id": job_id, "trace": trace, "status": "failed"},
                    )
        time.sleep(0.5)


if __name__ == "__main__":
    main()
