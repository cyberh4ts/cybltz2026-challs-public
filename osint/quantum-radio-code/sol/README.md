# Quantum Radio Code Writeup

## Overview

There are no files. The description is the opening line of the Wikipedia article on QR codes, followed by "our crew might know more, though you have to be specific what you ask for". The only QR codes in the hall are the ones on the crew lanyards, and nobody will hand one over unless you ask for it. So the first step is to walk up to a crew member and ask to scan their lanyard.

It opens a Bluesky profile, `cybl1tz.bsky.social`:

![The cybl1tz.bsky.social Bluesky profile: 15 posts, newest first, all short filler posts about running a CTF](evidence/01-profile.png)

Most of the posts are filler, but one stands out:

![A post from cybl1tz.bsky.social on 28 Nov 2026: "changed my handle because the tech lead said this is misuse of club property :("](evidence/02-hint-post.png)

The profile only shows the handle it has now, so the real question is what it used to be, and what that old handle was pointing at.

## The handle history

A Bluesky handle is only a label. Underneath it every account has a permanent identifier, a DID, and most DIDs are `did:plc:...` identifiers registered with the PLC directory. The directory keeps a public, signed log of every change ever made to an account, and that includes every handle it has had.

Resolve the handle to its DID, then read the audit log:

```sh
$ DID=$(curl -s "https://bsky.social/xrpc/com.atproto.identity.resolveHandle?handle=cybl1tz.bsky.social" | jq -r .did)
$ echo $DID
did:plc:6ynbj3k547nqddp7weggz6mr
$ curl -s "https://plc.directory/$DID/log/audit" | jq -r '.[] | "\(.createdAt)  \(.operation.alsoKnownAs[0])"'
2026-11-18T12:04:51.003Z  at://cybl1tz.bsky.social
2026-11-18T12:15:06.653Z  at://relay-67.cyberh4ts.com
2026-11-27T01:00:39.099Z  at://cybl1tz.bsky.social
```

Searching "bluesky handle history" also finds web tools that show the same list. Before it was renamed, the account was `relay-67.cyberh4ts.com`.

## The old handle

Bluesky lets you use a domain you own as your handle, so `relay-67.cyberh4ts.com` is a real host, and it still serves a page:

![https://relay-67.cyberh4ts.com/: a serial monitor capture of an ESP32-C3 booting, starting BLE as "dbg-test" and handling one connection](evidence/03-log-page.png)

The page is a serial monitor capture from an ESP32-C3, logging verbosely. The interesting lines:

```text
I (310) app: device name "dbg-test"
D (666) ble: adv data (31 bytes): 02 01 06 11 07 a2 e9 f7 23 ... 09 09 64 62 67 2d 74 65 73 74
D (668) ble: gatt chr d74dff66-49eb-441d-acd6-f81d79ce4fc2 handle 0x0010 props rd|wr
I (668) ble: adv start, svc d1bff1b6-dfe9-4580-9718-5fc323f7e9a2
I (48211) ble: conn 1 peer 5d:2a:91:e0:3c:77 (random)
I (50877) ble: rd 0x0010 -> "what's my name?"
I (57102) ble: wr 0x0010 <- "test"
I (57890) ble: rd 0x0010 -> "that's not my name."
```

This is a Bluetooth Low Energy (BLE) device. `adv start` means it is advertising, that is broadcasting its presence to anything nearby, with a custom service `d1bff1b6-...`. That service has one characteristic (a small value that can be read and written), and the log shows how it is used: someone connected, read `what's my name?`, wrote `test`, and was told that was not its name. The right answer for this unit would have been `dbg-test`.

`dbg-test` is clearly a unit on someone's bench. The "club property" it became is presumably in the hall, running the same firmware under the name from the subdomain.

## Finding the device

Any BLE scanner works. On a phone, nRF Connect (iOS and Android) or LightBlue are free. The hall is full of BLE devices, but filtering by the service UUID from the log, or just looking for the name, leaves one: `relay-67`. If it is weak or missing, walk towards the middle of the hall and watch its signal strength (RSSI) rise.

A scan from a laptop a few metres from the device, filtered on the service from the log:

```text
8 BLE devices nearby; advertising service d1bff1b6...:
  10:00:3B:CE:97:F2  relay-67  RSSI -49 dBm
```

## Getting the flag

Connect to `relay-67` and open the `d1bff1b6-...` service. It has the one characteristic from the log:

```text
service d1bff1b6-dfe9-4580-9718-5fc323f7e9a2
  characteristic d74dff66-49eb-441d-acd6-f81d79ce4fc2  [read, write]
```

Reading it gives the same prompt as on the bench, and the bench unit's name is not accepted:

```text
read: what's my name?
write 'dbg-test', read: that's not my name.
```

Write the text `relay-67` instead. In nRF Connect, tap the upload arrow and pick UTF-8 text, not hex. Then read it again:

```text
what's my name?
CYBLTZ2026{sh1tp0st1nG_0n_M41n}
```

The answer is not case-sensitive, and spaces or a newline around it are ignored.

The device keeps track of each connection separately. The flag is only ever sent to a connection that has just given the right answer, so it is never in the advertisement, and another team solving it shows you nothing.

This works because renaming something rarely erases it. The profile looks like it has moved on, but the identity underneath has a public history, and the old name still leads somewhere.

## Other ways in

- A team that scans the hall for BLE devices out of curiosity can find `relay-67`, connect, and guess that a device asking for its name wants its own name. That skips the Bluesky step entirely. It needs someone to think of scanning BLE in the first place, which is what the OSINT is for.
- Searching certificate transparency logs for `cyberh4ts.com` subdomains does not help. The page is served under the domain's existing wildcard certificate, so `relay-67` was never issued a certificate of its own.
- The traffic is not encrypted, so a BLE sniffer could capture another team's flag. That needs dedicated hardware and still requires knowing there is a BLE device to listen to.

## Flag

```text
CYBLTZ2026{sh1tp0st1nG_0n_M41n}
```

## Solve Script

`sol/solve.py` does the BLE half from a laptop with Bluetooth, using `bleak`. It finds `relay-67`, reads the prompt, writes the name and prints the reply:

```sh
$ uv run --with bleak sol/solve.py
what's my name?
CYBLTZ2026{sh1tp0st1nG_0n_M41n}
```
