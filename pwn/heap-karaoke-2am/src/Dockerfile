FROM debian:bookworm-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY karaoke.c .
RUN gcc -O2 -D_FORTIFY_SOURCE=0 -fno-stack-protector -no-pie -Wall -Wextra -Werror -o karaoke karaoke.c \
    && strip karaoke

FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends socat \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 10001 ctf

COPY --from=build /build/karaoke /home/ctf/karaoke
COPY run_session.sh /home/ctf/run_session.sh
RUN chmod 755 /home/ctf/karaoke /home/ctf/run_session.sh
USER ctf

EXPOSE 9002
CMD ["socat", "-d", "-T", "120", "TCP-LISTEN:9002,reuseaddr,fork,max-children=32", "EXEC:/home/ctf/run_session.sh,stderr"]
