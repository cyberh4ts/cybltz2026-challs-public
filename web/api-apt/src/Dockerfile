# Boot2root box. Unlike the non-root `ctf` template in CONTRIBUTING.md, this
# image intentionally runs root services (nginx, MariaDB) and a writable
# filesystem, with the app as `legion` and `sudo` intact: reaching root *inside*
# the container (via `sudo apt`) is the goal of API-APT 2. Docker is the
# isolation boundary, so deploy one instance per team.
FROM python:3.11-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        nginx \
        mariadb-server \
        sudo \
        less \
        procps \
        tini \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash legion

RUN echo 'legion ALL=(ALL) NOPASSWD: /usr/bin/apt' > /etc/sudoers.d/legion \
    && chmod 440 /etc/sudoers.d/legion

WORKDIR /app
COPY challenge/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY challenge/ /app/
COPY db/        /app/db/
COPY nginx/nginx.conf /etc/nginx/nginx.conf

RUN chmod -R 755 /app

# The flags are not baked into the image (CONTRIBUTING.md). They are mounted
# read-only by Compose and installed into this home directory and /root at boot
# by the entrypoint. The home directory itself is read-only to legion.
RUN chown -R legion:legion /home/legion \
    && chmod -R 500 /home/legion

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 80
# tini runs as PID 1 to reap the zombies players' shells leave behind and to
# forward signals, so the box behaves whether it is started by Compose or by a
# plain `docker run` (the finals CTFd plugin uses the latter, which drops
# Compose's init: true).
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
