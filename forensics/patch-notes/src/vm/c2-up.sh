#!/usr/bin/env bash
# Starts the mock C2 inside the winvm (dockur) container, which is the Windows
# VM's gateway and DNS server: gives the C2 a public-looking address, adds its
# DNS record to the container's dnsmasq, and serves c2.py on port 8080.
# Everything here is undone by recreating the container.
#
# c2-up.sh <C2 address> <C2 domain>
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)

docker cp "$HERE/../c2.py" winvm:/tmp/c2.py
docker exec -i winvm bash -s "$1" "$2" <<'INNER'
set -euo pipefail
ip=$1 domain=$2
ip addr replace "$ip/32" dev docker
# dockur's dnsmasq reads /etc/hosts and rereads it on SIGHUP.
hosts=$(grep -vF " $domain" /etc/hosts || true)
printf '%s\n%s %s\n' "$hosts" "$ip" "$domain" > /etc/hosts
pkill -HUP -x dnsmasq
pkill -f /tmp/c2.py || true
nohup python3 /tmp/c2.py "$ip" > /tmp/c2.log 2>&1 &
sleep 1; cat /tmp/c2.log
pgrep -f /tmp/c2.py >/dev/null || { echo "c2 failed to start" >&2; exit 1; }
echo "c2 up on $ip:8080 ($domain)"
INNER
