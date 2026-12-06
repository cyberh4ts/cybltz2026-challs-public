FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends socat \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
# main runs against the bundled libc/ld (RUNPATH=.), so the container's own
# libc is irrelevant and the base image needs no digest pin.
COPY --chmod=555 main ld-linux-x86-64.so.2 libc.so.6 ./

EXPOSE 1337
CMD ["socat", "-d", "TCP-LISTEN:1337,reuseaddr,fork,max-children=500,backlog=1024", "EXEC:timeout -s KILL 120 /app/main,su=ctf,stderr"]
