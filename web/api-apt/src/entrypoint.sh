#!/bin/bash
set -e

# Install the two flags from the read-only Compose mounts. They are kept out of
# the image (CONTRIBUTING.md: never bake the flag in) and placed here at boot
# with the ownership each stage needs: the user flag readable by legion, the
# root flag only by root. A missing mount aborts the boot rather than running a
# flagless box.
install -o legion -g legion -m 600 /run/flags/user.txt /home/legion/user.txt
install -o root -g root -m 600 /run/flags/root.txt /root/root.txt

service mariadb start
for i in $(seq 1 30); do
  mariadb -e "SELECT 1" &>/dev/null && break
  sleep 1
done

mariadb -e "CREATE DATABASE IF NOT EXISTS apiapt;"
mariadb -e "CREATE USER IF NOT EXISTS 'apiapt'@'localhost' IDENTIFIED BY 'c088586b9d7712073bd45964a3bb86418f0d3b95';"
mariadb -e "GRANT ALL PRIVILEGES ON apiapt.* TO 'apiapt'@'localhost';"
mariadb -e "FLUSH PRIVILEGES;"
mariadb apiapt </app/db/init.sql

nginx &

exec runuser -u legion -- \
  python3 -m uvicorn app:app --host 127.0.0.1 --port 8000 --app-dir /app
