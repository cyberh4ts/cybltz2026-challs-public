#!/usr/bin/env bash
# Regenerate the flag data, build Windows + Linux players, and zip them into ../distrib.
set -euo pipefail
cd "$(dirname "$0")"

UNITY="${UNITY:-$(ls -d "$HOME"/Unity/Hub/Editor/2022.3.*/Editor/Unity | sort -V | tail -1)}"

uv run gen_flag.py
rm -rf build
"$UNITY" -batchmode -nographics -projectPath unity -executeMethod Builder.Build -logFile build.log \
  || { grep -E "error|BUILD|FLAG|[Ll]icen" build.log | tail -30; exit 1; }
grep -E "^(BUILD|FLAG) " build.log

mkdir -p ../distrib
rm -f ../distrib/mind-the-gap-*.zip
(cd build/windows && zip -qr ../../../distrib/mind-the-gap-windows.zip . -x '*DoNotShip*')
(cd build/linux && zip -qr ../../../distrib/mind-the-gap-linux.zip . -x '*DoNotShip*')
ls -lh ../distrib
