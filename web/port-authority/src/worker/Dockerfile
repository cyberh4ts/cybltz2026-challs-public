FROM python:3.14-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY renderer/label_renderer.c .
RUN gcc -O2 -Wall -Wextra -s -o label_renderer label_renderer.c

FROM python:3.14-slim

WORKDIR /app
COPY --from=build /build/label_renderer /usr/local/bin/label_renderer
RUN useradd -r -u 10001 ctf \
    && mkdir -p /run/secrets /var/lib/port-authority/jobs /opt/port-authority/profiles \
    && chown -R ctf:ctf /app /run/secrets /var/lib/port-authority /opt/port-authority
COPY --chown=ctf:ctf worker.py .
COPY --chown=ctf:ctf profiles /opt/port-authority/profiles

USER ctf
CMD ["python", "worker.py"]
