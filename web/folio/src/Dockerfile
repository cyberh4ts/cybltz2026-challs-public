FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    CHROME_BINARY=/usr/bin/chromium \
    CHROMEDRIVER_BINARY=/usr/bin/chromedriver

# The review bot drives headless Chromium. gosu sets HOME from passwd and
# Chromium needs a writable HOME, so ctf's home is the /tmp tmpfs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver gosu \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --user-group --no-create-home --home-dir /tmp --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY templates ./templates
COPY static ./static
COPY --chmod=755 entrypoint.sh ./

EXPOSE 5000
# No USER line: entrypoint.sh starts as root to chown the SQLite data volume
# (/app/data), then execs Waitress as ctf via gosu.
ENTRYPOINT ["/app/entrypoint.sh"]
