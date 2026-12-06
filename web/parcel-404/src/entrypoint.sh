#!/bin/sh
# ByteExpress container entrypoint.
#
# Runs as root on container start so it can prepare runtime directories,
# then drops to the unprivileged `ctf` before executing application
# code (Requirement 16.2).
#
# Responsibilities:
#   1. Preserve shared-instance state on restarts. RESET_ON_BOOT=1 explicitly
#      wipes it for local debugging.
#   2. Ensure /app/data and /app/keys/integrations exist with correct
#      ownership (the latter is the ctf-writable exception inside the
#      otherwise read-only key directory).
#   3. Generate /app/keys/authentication/v1/customer.key only when absent.
#   4. Generate /app/data/flask_secret, separate from the JWT `token`
#      cookie mechanism.
#   5. Hand off to Gunicorn as `ctf`.

set -e

DATA_DIR="/app/data"
KEY_DIR="/app/keys"
INTEGRATIONS_DIR="${KEY_DIR}/integrations"
CUSTOMER_KEY_FILE="${KEY_DIR}/authentication/v1/customer.key"
FLASK_SECRET_FILE="${DATA_DIR}/flask_secret"
RESET_ON_BOOT="${RESET_ON_BOOT:-0}"

# Reset per-instance mutable state unless explicitly disabled.
if [ "${RESET_ON_BOOT}" = "1" ]; then
    rm -rf "${DATA_DIR:?}/"* "${DATA_DIR:?}/".[!.]* "${DATA_DIR:?}/"..?* 2>/dev/null || true
    rm -rf "${INTEGRATIONS_DIR:?}/"* "${INTEGRATIONS_DIR:?}/".[!.]* "${INTEGRATIONS_DIR:?}/"..?* 2>/dev/null || true
    rm -f "${CUSTOMER_KEY_FILE}"
fi

mkdir -p "${DATA_DIR}" "${INTEGRATIONS_DIR}"
chown -R ctf:ctf "${DATA_DIR}" "${INTEGRATIONS_DIR}"
chmod 755 "${INTEGRATIONS_DIR}"

# Generate the legitimate JWT signing key once. The authentication directory
# is a persistent volume, separate from the ctf-writable integrations.
mkdir -p "$(dirname "${CUSTOMER_KEY_FILE}")"
if [ ! -s "${CUSTOMER_KEY_FILE}" ]; then
    python3 -c "import secrets; print(secrets.token_hex(32))" > "${CUSTOMER_KEY_FILE}"
fi
# Lock down the customer key subtree (authentication/...): root-owned,
# files read-only, directories traverse-only. It must stay outside the
# ctf-writable integrations/ exception.
chown -R root:root "${KEY_DIR}/authentication"
find "${KEY_DIR}/authentication" -type f -exec chmod 444 {} \;
find "${KEY_DIR}/authentication" -type d -exec chmod 555 {} \;
# Read/execute only for /app/keys itself; the integrations/ subdirectory
# keeps its own ctf-writable mode set just above. The image already sets this,
# so only touch it if needed (the root filesystem is read-only in compose).
[ "$(stat -c %a "${KEY_DIR}")" = 555 ] || chmod 555 "${KEY_DIR}"

# The Flask session key must likewise survive restarts.
if [ ! -f "${FLASK_SECRET_FILE}" ]; then
    python3 -c "import secrets; print(secrets.token_hex(32))" > "${FLASK_SECRET_FILE}"
    chown ctf:ctf "${FLASK_SECRET_FILE}"
    chmod 600 "${FLASK_SECRET_FILE}"
fi

exec gosu ctf gunicorn \
    --workers "${GUNICORN_WORKERS:-4}" \
    --worker-class gthread \
    --threads "${GUNICORN_THREADS:-8}" \
    --worker-tmp-dir /dev/shm \
    --timeout 30 \
    --max-requests 5000 \
    --max-requests-jitter 500 \
    --bind 0.0.0.0:5000 \
    app:app
