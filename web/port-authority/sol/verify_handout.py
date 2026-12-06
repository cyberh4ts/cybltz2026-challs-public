#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "distrib"
REQUIRED = [
    "sample_manifest.json",
    "label_renderer",
    "label_renderer.sha256",
]
FLAG_RE = re.compile(rb"CYBLTZ2026\{[^}]+\}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    missing = [name for name in REQUIRED if not (DIST / name).exists()]
    if missing:
        raise SystemExit(f"missing handout files: {', '.join(missing)}")
    if not os.access(DIST / "label_renderer", os.X_OK):
        raise SystemExit("distrib/label_renderer is not executable")
    for name in ["sample_manifest.json"]:
        if FLAG_RE.search((DIST / name).read_bytes()):
            raise SystemExit(f"flag-shaped public canary found in {name}")
    expected = (DIST / "label_renderer.sha256").read_text().split()[0]
    actual = sha256(DIST / "label_renderer")
    if expected != actual:
        raise SystemExit(f"label_renderer sha256 mismatch: {expected} != {actual}")
    for path in DIST.iterdir():
        if path.is_file():
            data = path.read_bytes()
            if (
                b"BR42-A13428DC7E9AAD8EFBFAB5D1" in data
                or b"7h3_r3nD3r3r_7ru573d_7h3_pr0f1l3" in data
            ):
                raise SystemExit(f"production capability leaked in {path.name}")
    print("OK port_authority handout")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
