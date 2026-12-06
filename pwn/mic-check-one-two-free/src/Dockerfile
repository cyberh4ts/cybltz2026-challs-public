FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY mic_check.c .
RUN gcc -O1 -fno-stack-protector -no-pie -Wall -Wextra -Werror -o mic_check mic_check.c

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends socat && rm -rf /var/lib/apt/lists/* && useradd -r -u 10001 ctf
COPY --from=build /build/mic_check /home/ctf/mic_check
COPY run_session.sh /home/ctf/run_session.sh
RUN chmod 755 /home/ctf/mic_check /home/ctf/run_session.sh
USER ctf
EXPOSE 8112
CMD ["socat","-d","-T","120","TCP-LISTEN:8112,reuseaddr,fork,max-children=32","EXEC:/home/ctf/run_session.sh,stderr"]

