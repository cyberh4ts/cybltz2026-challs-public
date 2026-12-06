# The Rain Has a Public Key Writeup

## Overview

A weather station signs its rainfall reports. During a sensor fault it signed
its two reports using secret numbers that were related in a known way. That
mistake lets us work out the station's private signing key with a little
algebra. The key, together with 16 bytes we recovered in Same Kopi, Different
Cup, opens the sealed receipt that holds the flag.

## The handout

`rain_reports.json` holds everything for this part. The long numbers are
shortened here:

```text
p, q, g      the group the signatures live in (q is a 256-bit prime)
public       the station's public key
reports
  1. message "02:05:00|rain_mm=0"   rainfall 0   R = 6395...  s = 3165...
  2. message "02:05:17|rain_mm=7"   rainfall 7   R = 3875...  s = 1998...
sealed       "LXt1lrZRwj8SIUIEnsIFU3baUSZgHKB5YGqkMuWiJowbUASn"
```

The challenge description gives the scheme. The lines that matter first are:

```text
Signature: R = g^k mod p; s = (k + e*x) mod q.
Dry-sensor fault: k2-k1 = (rainfall2-rainfall1)*65537 mod q.
```

We also need `known_order.txt` and `receipts.txt` from Same Kopi, Different
Cup.

## Step 1 - What a signature hides

Each report comes with a signature made of two numbers, `R` and `s`. Three
values go into it:

- `x` is the station's private key. It is the same for every report, and it is
  what we want.
- `k` is a fresh secret number (a _nonce_) picked for each report.
- `e` is a hash of the message and `R`. Anyone can compute it.

They are tied together by:

```text
s = k + e*x   (mod q)
```

For one report we know `s` and `e`, but both `k` and `x` are unknown. One
equation with two unknowns cannot be solved, which is what keeps `x` safe as
long as every `k` is random and unrelated to the others.

## Step 2 - Why the fault breaks it

Write the equation for reports 1 and 2:

```text
s1 = k1 + e1*x
s2 = k2 + e2*x
```

That is two equations with three unknowns (`k1`, `k2`, `x`), so still stuck.
But the fault tells us how far apart the two nonces are:

```text
k2 - k1 = (rainfall2 - rainfall1) * 65537 = (7 - 0) * 65537 = 458759
```

Subtract the first equation from the second:

```text
s2 - s1 = (k2 - k1) + (e2 - e1)*x
```

Now `k2 - k1` is a known number, so `x` is the only unknown left:

```text
x = (s2 - s1 - 458759) / (e2 - e1)   (mod q)
```

"Dividing" modulo `q` means multiplying by the modular inverse, which Python
does with `pow(value, -1, q)`.

## Step 3 - Recover the private key

First compute `e` for both reports. The description is precise about what gets
hashed: the message, a `|` character, then `R` written as a decimal number,
with no newline.

```python
import base64
import hashlib
import json

doc = json.load(open("rain_reports.json"))
p, q, g, public = doc["p"], doc["q"], doc["g"], doc["public"]
r1, r2 = doc["reports"]


def challenge(report):
    blob = report["message"].encode() + b"|" + str(report["R"]).encode()
    return int.from_bytes(hashlib.sha256(blob).digest(), "big") % q


e1, e2 = challenge(r1), challenge(r2)
print("e1 =", e1)
print("e2 =", e2)
```

```
e1 = 18333227655513544652405333492296759535661202339846159300935093019846037783277
e2 = 32974461930251907917311514439091057589700038131067433222655218734765164299503
```

Then apply the formula from Step 2 and check the result against the public
key:

```python
delta = (r2["rainfall"] - r1["rainfall"]) * 65537
print("delta =", delta)
x = (r2["s"] - r1["s"] - delta) * pow(e2 - e1, -1, q) % q
print("x =", x)
print("matches public key:", pow(g, x, p) == public)
```

```
delta = 458759
x = 17151493350269726687387740635858725324408677815697464406168450594924795787459
matches public key: True
```

The private key must match the public key, `g^x mod p == public`, and it
does. `True` means we have the station's real private key.

## Step 4 - Bring in the bytes from Part 1

The private key alone does not open the seal. The description says:

```text
Legacy binding = first 16 bytes of the XOR keystream recovered from the known receipt in Same Kopi, Different Cup.
Receipt key = SHA256(ASCII(decimal(x)) || legacy binding).digest() (raw 32 bytes).
```

So we repeat the first step of Part 1: XOR `known_order.txt` (without its
trailing newline) with the `known=` receipt, and keep the first 16 bytes.

```python
known = open("known_order.txt", "rb").read().rstrip(b"\r\n")
receipts = dict(line.split("=", 1) for line in open("receipts.txt").read().split())
keystream = bytes(a ^ b for a, b in zip(known, bytes.fromhex(receipts["known"])))
binding = keystream[:16]
print("binding =", binding.hex())
```

```
binding = 93b2fe61649799aa1cda98e2e0eaab80
```

These are 16 raw bytes. Using the 32 hex characters as text instead would give
the wrong key.

## Step 5 - Open the sealed receipt

The receipt key is the SHA-256 of `x` written as decimal digits, followed by
the 16 binding bytes. The `sealed` field is base64, and the flag is XORed with
the 32-byte key, repeating the key when it runs out:

```python
key = hashlib.sha256(str(x).encode() + binding).digest()
sealed = base64.b64decode(doc["sealed"])
print(bytes(c ^ key[i % 32] for i, c in enumerate(sealed)).decode())
```

```
CYBLTZ2026{dry_53n50R_w37_51gn47ur3}
```

## Flag

```text
CYBLTZ2026{dry_53n50R_w37_51gn47ur3}
```

## Solve script

`sol/solve.py` does the same thing using only the Python standard library. It
takes the path to `rain_reports.json` as an optional argument, and `--kopi-dir`
points it at the folder holding Part 1's two files.

```
$ python sol/solve.py rain_reports.json --kopi-dir .
CYBLTZ2026{dry_53n50R_w37_51gn47ur3}
```
