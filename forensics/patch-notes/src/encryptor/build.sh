#!/usr/bin/env bash
# Builds encryptor.exe byte-identically to the one in distrib/: build.sh <out.exe>
# Go 1.25 because Ghidra 12.1 only recovers Go symbols for Go 1.25 and older.
set -euo pipefail
out=$(realpath -m "$1")
cd "$(dirname "$0")"
GOTOOLCHAIN=go1.25.14 GOOS=windows GOARCH=amd64 CGO_ENABLED=0 \
  go build -buildvcs=false -ldflags="-s -w" -trimpath -o "$out" ./cmd
