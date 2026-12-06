#!/usr/bin/env bash
# Records the handout on the Windows VM prepared as EDGE-DB-002 (see
# ../../README.md): the victim's own dumpcap captures five minutes of ordinary
# traffic with the real encryptor.exe running in the middle. Writes distrib/
# and checks that sol/solve.py gets the flag from it.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(dirname "$HERE")
ROOT=$(dirname "$SRC")
WORK=$(mktemp -d)

SKEW_MS=-221600     # victim clock minus real time
CAPTURE_S=300
ENCRYPT_AT_S=170
C2_IP=203.0.113.47
C2_DOMAIN=q7m2vx0kf9ta.top
grep -qF "http://$C2_DOMAIN:8080/" "$SRC/encryptor/internal/checkin/checkin.go" ||
  { echo "C2_DOMAIN does not match the encryptor's check-in URL" >&2; exit 1; }

# The VM reads its hardware clock as local time, so set the victim clock from
# the host's real UTC rather than nudging whatever Windows currently shows.
set_clock() {
  echo "Set-Date ([DateTimeOffset]::FromUnixTimeMilliseconds($(($(date +%s%3N) + $1))).LocalDateTime) | Out-Null"
}

# w32time is disabled on the victim, so a skewed clock would otherwise stay
# skewed after a failed run.
cleanup() {
  rm -rf "$WORK"
  [[ ${recording:-} ]] || return 0
  winvm run "Stop-ScheduledTask pn-run -ErrorAction SilentlyContinue
Unregister-ScheduledTask pn-run -Confirm:\$false -ErrorAction SilentlyContinue
Get-Process msedge, dumpcap, encryptor -ErrorAction SilentlyContinue | Stop-Process -Force
$(set_clock 0)" >/dev/null || echo "warning: could not reset the VM's clock" >&2
}
trap cleanup EXIT

"$SRC/encryptor/build.sh" "$WORK/encryptor.exe"
python3 "$SRC/make_db.py" "$WORK/database.db"

echo "warm-up: let Edge and Defender fetch their updates before recording"
winvm start msedge 'https://www.wikipedia.org/' >/dev/null 2>&1 || true
winvm run 'Update-MpSignature -ErrorAction SilentlyContinue; usoclient StartScan; Start-Sleep 90
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force' >/dev/null 2>&1 || true

bash "$HERE/c2-up.sh" "$C2_IP" "$C2_DOMAIN"
winvm put "$WORK/database.db" 'C:/ProgramData/TopSecret/'
winvm put "$WORK/encryptor.exe" 'C:/Windows/Temp/'
winvm put "$HERE/pn-run.ps1" 'C:/Windows/Temp/'

recording=1
# A SYSTEM scheduled task, because a Start-Job dies with this SSH session.
winvm run "\$ErrorActionPreference = 'Stop'
Remove-Item C:\ProgramData\cap.pcapng, C:\ProgramData\TopSecret\database.db.enc -ErrorAction SilentlyContinue
$(set_clock $SKEW_MS)
\$a = New-ScheduledTaskAction -Execute powershell.exe -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\Windows\Temp\pn-run.ps1 -CaptureSeconds $CAPTURE_S -EncryptAtSeconds $ENCRYPT_AT_S'
Register-ScheduledTask -TaskName pn-run -Action \$a -User SYSTEM -RunLevel Highest -Force | Out-Null
Start-ScheduledTask pn-run
'recording'"

# Someone is using the box while it happens. neverssl.com is the one site Edge
# won't upgrade to HTTPS, so its visits give the capture Date headers that
# aren't the C2's.
# drun, not run: Edge has to open in the desktop session.
for url in https://en.wikipedia.org/wiki/Merlion http://neverssl.com/ https://github.com/trending \
           https://www.gov.sg/ http://neverssl.com/ https://info.cern.ch/ \
           https://stackoverflow.com/questions http://neverssl.com/ https://www.wikipedia.org/; do
  sleep 26
  winvm drun "Start-Process msedge '$url'" >/dev/null
done

winvm run 'while ((Get-ScheduledTask pn-run).State -eq "Running") { Start-Sleep 2 }
Get-ChildItem C:\ProgramData\TopSecret | Format-Table Name, Length'
winvm get 'C:/ProgramData/cap.pcapng' "$WORK/capture.pcapng"
winvm get 'C:/ProgramData/TopSecret/database.db.enc' "$WORK/database.db.enc"

echo "C2 responses in the capture (the writeup quotes these):"
c2_http="ip.src == $C2_IP && http.response"
tshark -r "$WORK/capture.pcapng" -Y "$c2_http" \
  -T fields -e frame.number -e frame.time_utc -e http.response.code -e http.date
date=$(tshark -r "$WORK/capture.pcapng" -Y "$c2_http && http.response.code == 200" -T fields -e http.date)
retry=$(tshark -r "$WORK/capture.pcapng" -Y "$c2_http && http.response.code == 503" | wc -l)
decoys=$(tshark -r "$WORK/capture.pcapng" -Y "http.date && !(ip.src == $C2_IP)" | wc -l)
echo "other responses with a Date header: $decoys"
# The writeup's traps need the 503 and plenty of unrelated Date headers.
((retry == 1 && decoys >= 10)) || { echo "capture lacks the 503 or the decoy Date headers" >&2; exit 1; }
c2_post="ip.dst == $C2_IP && http.request"
read -r mac body < <(tshark -r "$WORK/capture.pcapng" -Y "$c2_post" -T fields -e eth.src -e http.file_data | head -1) ||
  { echo "no check-in POST in the capture" >&2; exit 1; }
host=$(xxd -r -p <<<"$body" | jq -r .host)
flag=$(uv run -q "$ROOT/sol/solve.py" "$WORK/database.db.enc" "$host" "$mac" "$date")
expected=$(sqlite3 "$WORK/database.db" 'SELECT value FROM flag')
[[ $flag == "$expected" ]] || { echo "solve.py printed '$flag', not $expected" >&2; exit 1; }
echo "solve.py gets $flag from $host|$mac|$(date -d "$date" +%s) (Date: $date)"
cp "$WORK/capture.pcapng" "$WORK/database.db.enc" "$WORK/encryptor.exe" "$ROOT/distrib/"
echo "recorded $ROOT/distrib"
