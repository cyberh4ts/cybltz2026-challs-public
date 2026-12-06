#!/bin/sh
# Each TCP client gets its own heap and a bounded, disposable process.
set -eu
ulimit -c 0
ulimit -t 20
ulimit -v 16384
ulimit -n 32
exec /usr/bin/timeout --signal=KILL 120 /home/ctf/mic_check
