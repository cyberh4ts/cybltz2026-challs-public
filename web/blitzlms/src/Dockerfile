# Boot2root box. Unlike the non-root `ctf` template in CONTRIBUTING.md, this
# image intentionally runs root services and a writable filesystem: sshd and
# sudo are the challenge, and reaching root *inside* the container is the goal.
# Docker is the isolation boundary, so deploy one instance per team.
FROM node:20-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    NEXT_TELEMETRY_DISABLED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        openssh-server \
        sudo \
        zip \
        unzip \
        python3 \
        sqlite3 \
        ca-certificates \
        procps \
        tini \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash blitz \
    && echo 'blitz:1520zippo' | chpasswd

RUN echo 'blitz ALL=(ALL) /usr/bin/cat' > /etc/sudoers.d/blitz \
    && chmod 440 /etc/sudoers.d/blitz

# blitz's SSH keypair and the host keys are generated per-instance at startup
# (see entrypoint.sh), not baked here: a build-time key would be identical in
# every team's container, so stealing one team's id_rsa would open all of them.
# The package's build-time host keys are removed so ssh-keygen -A regenerates
# them per-instance on first boot.
RUN mkdir -p /run/sshd \
    && rm -f /etc/ssh/ssh_host_* \
    && sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config \
    && sed -i 's/^#\?PubkeyAuthentication.*/PubkeyAuthentication yes/' /etc/ssh/sshd_config \
    && sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config

RUN mkdir -p /opt/backups

COPY sqlite-backup-1507a61e.db.zip /opt/backups

RUN chown -R root:root /opt \
    && find /opt -type d -exec chmod 755 {} + \
    && find /opt -type f -exec chmod 644 {} +

WORKDIR /app
COPY challenge/package.json ./
RUN npm install --no-audit --no-fund

COPY challenge/ ./
ENV NODE_ENV=production \
    DATA_DIR=/tmp
RUN npm run build \
    && chown -R blitz:blitz /app

# The home directory is read-only to blitz; the flag and SSH key are installed
# into it by root at startup (flag from the Compose mount, key per-instance).
RUN chmod -R 500 /home/blitz

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

RUN userdel node \
    && rm -rf /home/node

EXPOSE 22 3000
# tini runs as PID 1 to reap the zombies players' shells leave behind and to
# forward signals, so the box behaves whether it is started by Compose or by a
# plain `docker run` (the finals CTFd plugin uses the latter, which drops
# Compose's init: true).
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
