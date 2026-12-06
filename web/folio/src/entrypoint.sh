#!/bin/sh
# Folio container entrypoint.
#
# Runs as root on container start so it can prepare the writable data volume,
# then drops to the unprivileged `ctf` user before executing Waitress.
#
#   1. Ensure /app/data exists and is owned by ctf (SQLite database lives here).
#      RESET_ON_BOOT=1 wipes it for local debugging.
#   2. Hand off to Waitress as `ctf`.
#
# One process owns the in-memory review queue and the pool of headless
# Chromium review workers. Waitress buffers request headers in its async loop
# and only hands complete requests to its thread pool, so slow-trickling
# clients hold a socket, not a worker thread.

set -e

DATA_DIR="/app/data"
RESET_ON_BOOT="${RESET_ON_BOOT:-0}"

if [ "${RESET_ON_BOOT}" = "1" ]; then
    rm -rf "${DATA_DIR:?}/"* "${DATA_DIR:?}/".[!.]* "${DATA_DIR:?}/"..?* 2>/dev/null || true
fi

mkdir -p "${DATA_DIR}"
chown -R ctf:ctf "${DATA_DIR}"

exec gosu ctf waitress-serve \
    --host 0.0.0.0 \
    --port 5000 \
    --threads "${WAITRESS_THREADS:-16}" \
    --connection-limit 4000 \
    --channel-timeout 30 \
    --asyncore-use-poll \
    app:app
