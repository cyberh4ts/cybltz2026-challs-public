# blitzLMS 2

The privilege-escalation half of the blitzLMS box. Once you have a `blitz` shell from the [blitzLMS](../../web/blitzlms/README.md) web challenge, a forgotten encrypted backup takes you to root: it uses legacy ZipCrypto with a known-plaintext weakness, the recovered database holds a crackable password hash, and a `sudo` misconfiguration reads the root flag.

## Challenge Description

- Category: Misc
- Difficulty: Medium
- Author: @cane
- Files: None (shares the blitzLMS box; no separate handout)

> You have a foothold on the blitzLMS box as `blitz`. IT left a backup lying around that they really should have deleted. Finish the job and become root.
>
> This uses your team's blitzLMS instance, started with the button on the blitzLMS challenge. The instance details there also show its SSH port.

## How It Works

The blitzLMS web challenge's arbitrary read exposes `/home/blitz/.ssh/id_rsa`, and the box accepts that key for SSH, so you land a real `blitz` shell.

From there, `/opt/backups/sqlite-backup-1507a61e.db.zip` is world-readable. It is a legacy ZipCrypto-encrypted archive, and — this is the point — the database inside is stored **uncompressed**. A SQLite file always begins with the fixed 16-byte header `SQLite format 3\0`, so you have 16 bytes of known plaintext at a known offset. That is exactly what [bkcrack](https://github.com/kimci86/bkcrack) needs for its known-plaintext attack on ZipCrypto: it recovers the archive's internal keys in seconds, no password guessing involved.

With the keys the archive decrypts to a SQLite database whose `users` table stores md5 password hashes. blitz's hash cracks against rockyou (`john --format=raw-md5`) to a weak password. The sudoers policy is `blitz ALL=(ALL) /usr/bin/cat` — any file, as root, but with a password — so the cracked password plus `sudo cat /root/flag.txt` prints the root flag.

## Intended Solve

1. Use the blitzLMS web arbitrary-read to grab `/home/blitz/.ssh/id_rsa`, then `ssh -i id_rsa -p <ssh-port> blitz@<CHALLENGE_HOST>`, using the instance's port mapped from 22.
2. Copy the world-readable `/opt/backups/sqlite-backup-1507a61e.db.zip`.
3. `bkcrack` the archive with the 16-byte `SQLite format 3\0` known plaintext; decrypt it to a SQLite database.
4. Read blitz's md5 hash from the `users` table and crack it against rockyou with john.
5. `echo <password> | sudo -S cat /root/flag.txt`.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `sol/solve.py`: the root-flag solver (web read → SSH → bkcrack → john → `sudo cat`)
- `sol/README.md`: the writeup

The box image, the backup and the flags live under `web/blitzlms/src/`; this challenge adds no files of its own.

## Deployment

There is no separate deployment — this challenge shares the blitzLMS box. In the finals that is each team's own blitzLMS instance, started from CTFd's container plugin on the blitzLMS challenge, with the web app and SSH on two ports from 22040–22099. Locally, deploy `web/blitzlms` (see its README) and point the solver at the same host (web port `22032`, SSH port `22033`):

```sh
python3 sol/solve.py 127.0.0.1 22032 22033
```

The solver needs `ssh`, `bkcrack`, `sqlite3`, `john`, and a rockyou wordlist on the solving host.

## Flag Configuration

The root flag lives in `web/blitzlms/src/flags/root.txt`, is bind-mounted read-only by `web/blitzlms/compose.yaml` (or copied into the finals `cybltz/blitzlms:finals` image), and is installed to `/root/flag.txt` (root-owned, mode 600) at boot by the box's entrypoint. The image built from `src/Dockerfile` never contains it. To rotate, edit `web/blitzlms/src/flags/root.txt`, recreate the local container or rebuild the finals image, and update this `challenge.yml` to match.
