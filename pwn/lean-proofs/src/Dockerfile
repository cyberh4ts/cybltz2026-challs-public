FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends socat \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY --chown=root:root --chmod=555 proof libc.so.6 ld-linux-x86-64.so.2 ./
COPY --chown=root:root --chmod=444 flag.txt ./

EXPOSE 1337
# socat stays root so players can't kill the listener; each connection runs
# as ctf and its whole process group is killed after 120 s.
CMD ["socat", "-d", "TCP-LISTEN:1337,reuseaddr,fork,max-children=500,backlog=1024", "EXEC:timeout -s KILL 120 /app/proof,su=ctf,stderr"]
