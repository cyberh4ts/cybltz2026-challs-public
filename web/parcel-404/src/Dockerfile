# ByteExpress (Parcel 404) application image.
#
# Unlike the other challenges there is no `USER` here: entrypoint.sh starts
# as root to fix volume ownership and generate per-instance secrets, then
# execs Gunicorn as `ctf` via gosu.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends gosu \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py auth.py database.py ./
COPY templates ./templates
COPY static ./static
COPY --chmod=755 entrypoint.sh ./

# /app/keys is root-owned and read-only so ctf can read signing keys but not
# replace them. keys/integrations is the deliberate exception: ctf stores
# carrier signing secrets there. /app/data holds the SQLite database. All three
# writable paths are volumes in compose.yaml.
RUN mkdir -p /app/keys/authentication/v1 /app/keys/integrations /app/data \
    && chmod -R 555 /app/keys \
    && chown ctf:ctf /app/keys/integrations /app/data \
    && chmod 755 /app/keys/integrations \
    && sed -i 's/\r$//' entrypoint.sh

EXPOSE 5000
ENTRYPOINT ["/app/entrypoint.sh"]
