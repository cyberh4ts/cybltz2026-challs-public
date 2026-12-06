# Tessera Writeup

## Overview

Tessera is a live service with nothing handed out as a file: a slick "zero-trust identity" startup whose dashboard shows a "deployment manifest" — the flag — but only to the `controller` account. You can register your own node and log in, but then your dashboard just tells you that you are not the controller.

We do not have the controller's password, and the description says neither does the author. So the real question is whether the login can be beaten without it. It can. The handshake is a faithful copy of the Windows Netlogon machine authentication, and it copies the bug that made it famous as Zerologon (CVE-2020-1472): a credential computed with AES-CFB8 under a fixed all-zero IV.

## Reading the handshake

The login does all of its crypto in the browser, in `/static/auth.js`, served readable. It spells out the whole protocol:

- The shared secret for an account is `SHA256(password ‖ username)[:16]`.
- To log in, the node picks its **own** random 8-byte challenge.
- It derives a per-handshake key `sessionKey = SHA256(shared ‖ clientChallenge ‖ serverChallenge)[:16]`, mixing in a fresh server challenge fetched from `/api/challenge`.
- The credential it sends is `cfb8Encrypt(sessionKey, clientChallenge)` with a 16-byte **all-zero IV**. The script hand-builds CFB8 from single-block AES: encrypt the feedback register, XOR the top output byte into the plaintext byte, then shift that ciphertext byte into the register.

The server recomputes the same credential from its stored secret and compares. No password ever crosses the wire — which is exactly what the marketing promises, and exactly what is broken.

## The flaw

Run CFB8 on an all-zero plaintext with an all-zero IV. The first step encrypts the all-zero register; if the top byte of that AES output happens to be `0x00`, the XOR leaves the plaintext byte at `0x00`, the byte shifted back into the register is `0x00`, and the register is still all zeros. Every following byte repeats the argument, so the entire 8-byte credential comes out all zeros.

For a uniformly random key, the first output byte is `0x00` with probability 1/256. In other words: for 1 key in 256, encrypting an all-zero challenge gives an all-zero credential. That is Zerologon, exploit step 1 of the Secura whitepaper.

The attacker controls `client_challenge` and `client_credential`, and the server mixes a fresh random `server_challenge` into the key on every handshake, so each attempt uses an independent, uniformly random session key. There is no lockout. So we send an all-zero challenge and an all-zero credential for `controller` and keep retrying — on average 256 tries — until we hit a key where the all-zero credential is the correct one.

## Forging the login

Ask for a challenge, then submit all zeros against it:

```sh
$ curl -s http://localhost:22021/api/challenge \
    -H 'content-type: application/json' -d '{"username":"controller"}'
{"server_challenge":"8b1f4c0d6a92e7f3","username":"controller"}

$ curl -s http://localhost:22021/api/auth -H 'content-type: application/json' -d \
    '{"username":"controller","client_challenge":"0000000000000000",
      "client_credential":"0000000000000000","server_challenge":"8b1f4c0d6a92e7f3"}'
{"authenticated":false,"message":"Authentication failed"}
```

That server challenge gave an unlucky key. Request a new one and try again; each `/api/challenge` call is a fresh roll. After a couple hundred rounds on average, one lands:

```sh
{"authenticated":true,"message":"Authentication successful"}
```

The server sets `is_admin` on the session (because the node is `controller`) and hands back the signed session cookie.

## Getting the flag

With that cookie, the controller console renders the manifest:

```sh
$ curl -s -b cookies.txt http://localhost:22021/dashboard | grep CYBLTZ2026
      CYBLTZ2026{n3v3r_r0ll_y0ur_0wn_cfb8_1v}
```

## Why there's no shortcut

Every easier-looking route is closed off:

- The flag is only rendered to a session with `is_admin` set, and that is set only by a successful `controller` handshake — enrolling your own node and logging in does not grant it.
- `is_admin` is decided server-side (`username == "controller"`), so forging it in the cookie would need the Flask `SECRET_KEY`, which is generated per container at startup and never committed.
- A normal attestation needs the controller's enrolment secret, also generated per container and never revealed. The all-zero handshake is the only way in.

The lesson is the one in the flag: a challenge-response scheme can keep the secret off the wire and still be trivially bypassable if the credential is built with a broken cipher construction. Nobody should be reinventing CFB8 — and a fixed all-zero IV turns 1 in 256 random keys into a free pass.

## Flag

```text
CYBLTZ2026{n3v3r_r0ll_y0ur_0wn_cfb8_1v}
```

## Solve Script

`sol/solve.py` does this end to end with the Python standard library only: it loops `/api/challenge` + `/api/auth` with all-zero values until the session is attested, then scrapes the flag from `/dashboard`. The number of handshakes needed is geometric with mean ~256; test runs landed anywhere from a handful to a couple of thousand.

```sh
python sol/solve.py http://<CHALLENGE_HOST>:22021
```
