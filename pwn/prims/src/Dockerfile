# Pinned by digest: main uses the image's system libc, which must stay
# GLIBC 2.39-0ubuntu8.9 (distrib/libc.so.6) for the exploit offsets.
FROM ubuntu:24.04@sha256:534baea6a22c03a63003dbc8dbe78fe34bc0d7e595d9a9dc9834884ff530eb55

RUN apt-get update \
    && apt-get install -y --no-install-recommends socat \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY --chown=root:root --chmod=555 main ./
COPY --chown=root:root --chmod=444 flag.txt ./

EXPOSE 1337
# socat stays root so players can't kill the listener; each connection runs
# as ctf and its whole process group is killed after 120 s.
CMD ["socat", "-d", "TCP-LISTEN:1337,reuseaddr,fork,max-children=500,backlog=1024", "EXEC:timeout -s KILL 120 /app/main,su=ctf,stderr"]
