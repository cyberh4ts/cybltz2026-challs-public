# Quantum Radio Code

A finals-only OSINT challenge that ends in the hall. The QR code on the crew lanyards leads to a Bluesky profile whose owner changed handle after the tech lead called it "misuse of club property". Bluesky's public PLC audit log keeps the old handle, `relay-67.cyberh4ts.com`, which is a real site hosting a debug log from a Bluetooth Low Energy (BLE) test unit. Players find the matching device, `relay-67`, in the hall, connect, tell it its name, and get the flag.

## Challenge Description

- Category: OSINT
- Difficulty: Medium
- Author: @commit2main
- Files: None. Players start from the QR code on any crew lanyard.

> > A QR code, short for quick-response code, is a type of two-dimensional matrix barcode invented in 1994 by Masahiro Hara of the Japanese company Denso Wave for labelling automobile parts.
> >
> > — Wikipedia
>
> our crew might know more, though you have to be specific what you ask for :)

## How It Works

The lanyard QR points at `https://bsky.app/profile/cybl1tz.bsky.social`. That account's PLC audit log shows it was once `relay-67.cyberh4ts.com`, and that host serves a log page (`src/site/public/index.html`) captured from a bench unit called `dbg-test`, showing its service UUID, characteristic and the "what's my name?" exchange. The device in the hall runs the same firmware as that bench unit but advertises as `relay-67`:

- It advertises as `relay-67` with one custom service. Reading its characteristic gives `what's my name?`. Writing `relay-67` makes the next read on that connection return the flag; anything else gets `that's not my name.`. The flag is never broadcast.
- Names must be 8 characters or fewer to fit the advertisement; the build fails otherwise.
- 3 connections at most at once. Connections drop after 30 s idle, 60 s total, or 5 wrong answers.
- No encryption, on purpose. A BLE sniffer could capture the flag, which we accept.
- The screen is for crew and never shows the flag:

  ```text
  relay-67  ADV     ADV = advertising, FULL = 3/3 connected
  conn 1/3          connections right now
  ok 4 wr 37        solves / total answers since boot
  last 12s          time since last activity
  up 3h07m          uptime
  ```

  A corner dot blinks while it's running; if it stops, power-cycle. **BOO** toggles the screen. Don't hold BOO while powering on or pressing RST, or it boots into download mode.

The log page's boot section is a real capture from this board; the phone sessions after it are made up.

## Intended Solve

1. Ask a crew member to scan their lanyard QR code; it opens the Bluesky profile `cybl1tz.bsky.social`, where one post says the handle was changed because the tech lead called it "misuse of club property".
2. Resolve the handle to its DID and read the PLC directory audit log, which shows the old handle `relay-67.cyberh4ts.com`.
3. Visit `https://relay-67.cyberh4ts.com/`: a serial log from a BLE unit with the service and characteristic UUIDs and the "what's my name?" prompt.
4. Scan for BLE devices in the hall, connect to `relay-67`, write `relay-67` to the characteristic and read it again to get the flag.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/firmware/`: PlatformIO project for the ESP32-C3 OLED board. Flag, name and timeouts are in `src/config.h`.
- `src/site/`: the log page (`public/index.html`) and its Cloudflare Worker config.
- `src/setup/`: script that sets up Cloudflare and the Bluesky handle history.
- `sol/`: writeup and a laptop solver (`solve.py`).

## Deployment

### 1. Log page and Bluesky

`src/setup/setup.py` does both (Python standard library, plus `wrangler` through `bunx` or `npx`). Create the Bluesky account `cybl1tz.bsky.social` by hand first, then:

```sh
export CLOUDFLARE_API_TOKEN=... BSKY_IDENTIFIER=... BSKY_APP_PASSWORD=...
cd src/setup
python setup.py site              # A record + deploy the page as a Worker route
python setup.py old-handle        # handle -> relay-67.cyberh4ts.com
python setup.py post              # next line of posts.txt, at most once a day, 10:00-22:00 SGT
python setup.py new-handle        # later: handle -> cybl1tz.bsky.social
python setup.py check             # page, handle, audit log, crt.sh
```

Every step takes `--dry-run`. The token needs Zone:Read, DNS:Edit and Workers Routes:Edit on the zone and Workers Scripts:Edit on the account; the Bluesky login is the email plus an app password.

`post` was run once a day by a scheduled job at a random time between 10:00 and 22:00 SGT. Edit `posts.txt` freely; lines already posted are skipped. The hint post is in there too, but it's held back until `new-handle` has run.

While the handle is `relay-67`, `cybl1tz.bsky.social` is unclaimed and anyone could take it, so don't leave the gap too long, and only point the short link at it after `new-handle`.

The page is deployed on a Worker **route**, which uses the zone's existing wildcard certificate. `cyberh4ts.com` already has many subdomains on crt.sh, and Certified Leak teaches players to look there, so don't attach it as a Custom Domain or Pages domain: that would issue a new certificate and leak the subdomain. `check` confirms crt.sh stays clean.

### 2. Short link

Point the lanyard QR at `https://bsky.app/profile/cybl1tz.bsky.social`.

### 3. Device

```sh
cd src/firmware
pio run -t upload    # needs PlatformIO: uv tool install platformio
pio device monitor
```

Put it in the middle of Connexion 2, above head height, on a USB wall adapter. Power banks may switch off at this low a draw. Before doors open, check from the far corners of Connexion 1 and 3 that a phone (nRF Connect) can see it and connect.

If you swap the board, update its Bluetooth address on the log page.

### 4. Checking before the event

The Bluesky account and page are external, so check both are up before the event (`python setup.py check` covers the page, handle, audit log and crt.sh). From a laptop with Bluetooth near the device, `sol/solve.py` runs the BLE step end to end and prints the flag:

```sh
uv run --with bleak sol/solve.py
```

## Flag Configuration

The flag is in `src/firmware/src/config.h` and `challenge.yml`; change both and reflash. The writeup's `## Flag` section also quotes it.
