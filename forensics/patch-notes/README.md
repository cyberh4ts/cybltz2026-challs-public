# Patch Notes

Based on the club's DEF CON SG 2026 booth challenge ([cyberh4ts/dcsg-2026-chall](https://github.com/cyberh4ts/dcsg-2026-chall)), whose writeup is public. The description links it and calls this a follow-up. In v1 the Go "ransomware" keyed AES-CTR on `SHA256(hostname|MAC)` with a random nonce, and leaked the nonce to its C2. v2 is the patched version. It no longer sends the nonce and derives it from the key, and it adds the C2's clock to v1's key material. Taking time from the C2 rather than the local clock is a real anti-sandbox trick ([Check Point: Evasions, Timing](https://evasions.checkpoint.com/src/Evasions/techniques/timing.html)).

## Challenge Description

- Category: Forensics
- Difficulty: Medium
- Author: @commit2main
- Files: `distrib/encryptor.exe` (the stripped v2 Go encryptor), `distrib/database.db.enc` (the encrypted victim database), `distrib/capture.pcapng` (five minutes, 4,000 packets, recorded by dumpcap on a real Windows 10 victim while someone browses and Windows does its usual background traffic, with the encryptor running in the middle)

> A follow-up to our DEF CON SG 2026 challenge: https://github.com/cyberh4ts/dcsg-2026-chall
>
> The encryptor there leaked its nonce to the C2. This version (2.0.3) doesn't, and it no longer trusts the victim's system clock. Good luck!

## How It Works

What v2 does:

1. `POST http://q7m2vx0kf9ta.top:8080/checkin` with a victim ID (MD5 of `hostname|MAC`, kept from v1) and the hostname in plain text. It tries up to 10 times, 5 s apart, until it gets a 200 (a 410 stops it for good); the first attempt gets a 503.
2. Parses the `Date` header of the 200 response, sets `key = SHA256(f"{hostname}|{mac}|{unix_seconds}")` (the lowest-sorted MAC, lowercase) and `nonce = SHA256(key)[:16]`, then encrypts `C:\ProgramData\TopSecret\database.db` with AES-CTR and deletes the original.

All three key inputs are in the capture, but the victim's clock is skewed about 3m43s behind the C2, so packet timestamps, the 503's `Date` and other plain-HTTP `Date` headers are traps.

## Intended Solve

1. Reverse `encryptor.exe` (Go function names survive in `pclntab`) to find the check-in and the key derivation from hostname, MAC and the C2's `Date` header.
2. In the capture, resolve the C2 domain to `203.0.113.47` and read the two check-ins: the hostname from the JSON body, the MAC from the Ethernet source, and the `Date` of the `200 OK` (not the 503).
3. Convert the `Date` to Unix time, derive the key and nonce, decrypt the database with AES-CTR and read the flag from its only table.

The solve, the recorded values and the traps are in the writeup.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

Rebuilding just the exe doesn't need a new recording, as long as the Go source is unchanged: `src/encryptor/build.sh distrib/encryptor.exe`.

A new capture is needed when the encryptor or the traffic changes. Recording uses a Windows 10 VM run in [dockur/windows](https://github.com/dockur/windows), driven by `winvm`, a small wrapper around it that isn't part of this repository.

One-off victim setup (save the VM state afterwards as a snapshot, for example `patch-notes-victim`):

1. Start the container with v1's MAC: `WINVM_MAC=BC:24:11:11:5E:36 winvm up`.
2. In Windows: `Rename-Computer EDGE-DB-002`, a static IP `172.30.0.2/24` with gateway and DNS `172.30.0.1` (dockur's DHCP only serves the container's own MAC), and `Set-Service w32time -StartupType Disabled` so the skewed clock stays skewed. Reboot.
3. Install Wireshark (`Wireshark-x64.exe /S`) and Npcap with default options (the free Npcap installer has no silent mode, so click through it).
4. `New-Item -ItemType Directory C:\ProgramData\TopSecret`.

Then, with the container started as in step 1 (or from the snapshot):

```sh
./src/vm/record.sh
```

It takes about ten minutes and ends by printing the C2's responses and the Unix time the writeup quotes. Update the hostname, MAC and the C2 response's `Date` header in the solver commands (Deployment and `sol/README.md`), and the hostname, MAC and Unix time in the flag-change recipe in Flag Configuration.

## Layout

- `src/encryptor/`: the v2 Go source (forked from v1's `encryptor-src`); `build.sh` builds the shipped exe.
- `src/make_db.py`: builds the victim database with the flag from `challenge.yml`.
- `src/c2.py`: mock C2: 503 first, then 200, with real `Date` headers.
- `src/vm/c2-up.sh`: starts the C2 inside the Windows VM's dockur container (the VM's gateway and DNS server) at `203.0.113.47`, and adds the C2 domain to its dnsmasq.
- `src/vm/record.sh`: builds the binary and database, warms the VM up (so the big Edge and Defender updates stay out of the capture), skews the victim clock, records, writes `distrib/`, and checks that `sol/solve.py` gets the flag from it.
- `src/vm/pn-run.ps1`: the victim side of the recording: dumpcap, then the encryptor partway through.
- `sol/`: writeup and solve script.

## Deployment

Nothing to deploy: the three handout files are static and served by CTFd.

To check the handout, run the solver on the shipped database with the recorded values; it prints the flag:

```sh
uv run sol/solve.py distrib/database.db.enc EDGE-DB-002 bc:24:11:11:5e:36 "Tue, 01 Dec 2026 19:20:15 GMT"
```

## Flag Configuration

The flag lives in `challenge.yml`, in the encrypted database and in the writeup (`sol/README.md`); `src/make_db.py` reads it from `challenge.yml`. The key doesn't depend on the database, so changing just the flag doesn't need a new recording. Update `challenge.yml`, then rebuild the database and encrypt it with the recorded hostname, MAC and Unix time:

```sh
python3 src/make_db.py /tmp/database.db
key=$(printf 'EDGE-DB-002|bc:24:11:11:5e:36|1796152815' | sha256sum | cut -c1-64)
iv=$(printf '%s' "$key" | xxd -r -p | sha256sum | cut -c1-32)
openssl enc -aes-256-ctr -K "$key" -iv "$iv" -in /tmp/database.db -out distrib/database.db.enc
```
