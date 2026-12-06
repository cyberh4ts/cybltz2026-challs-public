"""Generate and verify the One More Commit Before Kopitiam handout."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

GIT_DATE = "1788108688 +0800"


def _git_env() -> dict[str, str]:
    # Ignore the organizer's own git config (commit signing, hooks, default
    # branch) so the bundle is reproducible and carries no personal metadata.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Afterlight Builder",
            "GIT_AUTHOR_EMAIL": "builder@afterlight.local",
            "GIT_COMMITTER_NAME": "Afterlight Builder",
            "GIT_COMMITTER_EMAIL": "builder@afterlight.local",
            "GIT_AUTHOR_DATE": GIT_DATE,
            "GIT_COMMITTER_DATE": GIT_DATE,
        }
    )
    return env


def _git(repo: Path, *args: str) -> str:
    git = shutil.which("git")
    if not git:
        raise RuntimeError("git is required")
    return subprocess.check_output(
        [git, *args], cwd=repo, env=_git_env(), text=True
    ).strip()


def generate_git(dist: Path, flag: str) -> None:
    with tempfile.TemporaryDirectory(prefix="afterlight-git-") as temp:
        repo = Path(temp) / "repo"
        repo.mkdir()
        _git(repo, "init", "-q", "-b", "main")
        (repo / "README.md").write_bytes(b"Kopitiam overnight build notes\n")
        _git(repo, "add", "README.md")
        _git(repo, "commit", "-q", "-m", "start overnight build")
        _git(repo, "checkout", "-q", "-b", "incident-note")
        (repo / "incident_note.txt").write_bytes(
            b"Build 7319 recovered token: PENDING-SUPERVISOR-SEAL\n"
            b"Status: draft; do not publish this receipt.\n"
        )
        _git(repo, "add", "incident_note.txt")
        _git(repo, "commit", "-q", "-m", "draft incident note before supervisor seal")
        (repo / "incident_note.txt").write_bytes(
            f"Build 7319 recovered token: {flag}\n".encode()
        )
        _git(repo, "add", "incident_note.txt")
        _git(repo, "commit", "-q", "-m", "record incident note before kopi")
        lost_commit = _git(repo, "rev-parse", "HEAD")
        _git(repo, "checkout", "-q", "main")
        (repo / "status.txt").write_bytes(b"build passed; incident branch removed\n")
        _git(repo, "add", "status.txt")
        _git(repo, "commit", "-q", "-m", "publish clean status")

        # Bundle every object, then drop the incident-note ref from the header
        # so the sealed commit travels in the pack without a branch name.
        bundle = Path(temp) / "complete.bundle"
        _git(repo, "bundle", "create", "-q", str(bundle), "--all")
        blob = bundle.read_bytes()
        split = blob.index(b"\n\n")
        header = [
            line
            for line in blob[:split].splitlines()
            if b"refs/heads/incident-note" not in line
        ]
        dist.mkdir(parents=True, exist_ok=True)
        (dist / "kopitiam.bundle").write_bytes(
            b"\n".join(header) + b"\n\n" + blob[split + 2 :]
        )
        (dist / "build_receipt.txt").write_bytes(
            f"overnight object receipt: {lost_commit[:12]}\n"
            "The branch label was removed after the bundle was sealed.\n".encode()
        )
    validate_git_bundle(dist)


def validate_git_bundle(dist: Path) -> None:
    bundle = (dist / "kopitiam.bundle").resolve()
    receipt = (
        (dist / "build_receipt.txt")
        .read_text(encoding="utf-8")
        .split("receipt:", 1)[1]
        .split()[0]
    )
    with tempfile.TemporaryDirectory(prefix="afterlight-git-validate-") as temp:
        repo = Path(temp)
        heads = _git(repo, "bundle", "list-heads", str(bundle)).splitlines()
        advertised = {ref: oid for oid, ref in (line.split() for line in heads)}
        if set(advertised) != {"refs/heads/main", "HEAD"}:
            raise RuntimeError(f"unexpected advertised refs: {sorted(advertised)}")
        _git(repo, "init", "-q")
        _git(repo, "bundle", "unbundle", str(bundle))
        if _git(repo, "cat-file", "-t", receipt) != "commit":
            raise RuntimeError("receipt does not name a commit")
        if "gpgsig" in _git(repo, "cat-file", "-p", receipt):
            raise RuntimeError("bundle commits are signed")
        if "CYBLTZ2026{" not in _git(repo, "show", f"{receipt}:incident_note.txt"):
            raise RuntimeError("sealed note does not carry the flag")
        if "CYBLTZ2026{" in _git(repo, "show", f"{receipt}^:incident_note.txt"):
            raise RuntimeError("draft note leaks the flag")
        sealed = _git(repo, "rev-parse", receipt)
        if _git(repo, "merge-base", advertised["HEAD"], sealed) == sealed:
            raise RuntimeError("receipt commit is reachable from main")
