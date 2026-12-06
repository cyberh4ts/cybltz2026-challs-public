#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/distrib"
cp "$ROOT/src/handout/sample_manifest.json" "$ROOT/distrib/sample_manifest.json"
if command -v gcc >/dev/null 2>&1; then
  gcc -O2 -Wall -Wextra -s -o "$ROOT/distrib/label_renderer" "$ROOT/src/worker/renderer/label_renderer.c"
  (cd "$ROOT/distrib" && sha256sum label_renderer > label_renderer.sha256)
  echo "built distrib/label_renderer"
else
  echo "gcc not found; distrib/label_renderer was not rebuilt" >&2
fi
