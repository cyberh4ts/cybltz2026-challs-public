# Orchid Has Two Shadows Writeup

## Overview

A registry hands out secret shares to operators. The secret is split so that
two shares from the same operator are enough to rebuild it. The registry
stores names exactly as typed, but the system treats names that look the same
as one operator, so the Orchid operator ended up with two shares under two
different-looking names. We find those two rows, remove the mask on their
shares using the key from The Rain Has a Public Key, and rebuild the secret
that opens the sealed token.

## The handout

`orchid_transcript.json` has a prime `modulus`, a `secret_commitment`, a
`sealed` token, and eight registry rows. Each row has a `masked_share` (a long
number, left out here):

```text
slot 1  IRIS
slot 2  ＯＲＣＨＩＤ
slot 3  AZALEA
slot 4  orchid
slot 5  LOTUS
slot 6  ORCHID
slot 7  ＪＡＳＭＩＮＥ
slot 8  ｏｒｃｈｉｄ
```

We also need `rain_reports.json` from The Rain Has a Public Key, and
`known_order.txt` and `receipts.txt` from Same Kopi, Different Cup.

The protocol in the description tells us three things we will use in order:

1. The shares are hidden behind a mask, and the mask needs the receipt key
   from Part 2.
2. Rows with the same _canonical_ (normalized) name belong to the same
   operator.
3. Each operator's shares are points on a straight line, and the secret is
   where that line crosses slot zero.

## Step 1 - Rebuild the key from Parts 1 and 2

The description says the share-wrap key is the receipt key from Part 2:

```text
SHA256(ASCII(decimal(signing x)) || first 16 raw keystream bytes from the Same Kopi, Different Cup known receipt).digest()
```

This is exactly what the first two challenges had us compute, so we repeat
it: recover the signing key `x` from the two rain reports, recover the first 16
keystream bytes from the known receipt, and hash them together.

```python
import base64
import hashlib
import hmac
import json
import unicodedata

rain = json.load(open("rain_reports.json"))
q = rain["q"]
r1, r2 = rain["reports"]


def challenge(report):
    blob = report["message"].encode() + b"|" + str(report["R"]).encode()
    return int.from_bytes(hashlib.sha256(blob).digest(), "big") % q


delta = (r2["rainfall"] - r1["rainfall"]) * 65537
x = (r2["s"] - r1["s"] - delta) * pow(challenge(r2) - challenge(r1), -1, q) % q
print("x matches public key:", pow(rain["g"], x, rain["p"]) == rain["public"])

known = open("known_order.txt", "rb").read().rstrip(b"\r\n")
receipts = dict(line.split("=", 1) for line in open("receipts.txt").read().split())
keystream = bytes(a ^ b for a, b in zip(known, bytes.fromhex(receipts["known"])))
key = hashlib.sha256(str(x).encode() + keystream[:16]).digest()
print("receipt key =", key.hex())
```

```
x matches public key: True
receipt key = 6e2237dae20bf00f20173960ecbb5a6645b464163243d74a5735910382cc12bb
```

## Step 2 - Find the names that are the same operator

Some of the names use _fullwidth_ letters. `ＯＲＣＨＩＤ` and `ORCHID` look
alike but are different characters, so the registry gave them separate slots.

Unicode has a standard way to fold look-alike characters into their plain
form, called NFKC normalization. Python has it built in. Run every name
through it:

```python
doc = json.load(open("orchid_transcript.json", encoding="utf-8"))
p = doc["modulus"]
for row in doc["registry"]:
    canonical = unicodedata.normalize("NFKC", row["raw_identity"])
    print(row["slot"], row["raw_identity"], "->", canonical)
```

```
1 IRIS -> IRIS
2 ＯＲＣＨＩＤ -> ORCHID
3 AZALEA -> AZALEA
4 orchid -> orchid
5 LOTUS -> LOTUS
6 ORCHID -> ORCHID
7 ＪＡＳＭＩＮＥ -> JASMINE
8 ｏｒｃｈｉｄ -> orchid
```

Two pairs of rows now share a name:

- slots 2 and 6 are both `ORCHID`;
- slots 4 and 8 are both `orchid`.

NFKC does not change upper and lower case, so `ORCHID` and `orchid` are still
two different operators. One of these pairs is the one we want; we will let
the commitment decide in Step 4.

## Step 3 - Remove the mask from the shares

Each `masked_share` is the real share XORed with a mask. The description says
how the mask is made: an HMAC-SHA256, keyed with the receipt key, over the
text `ORCHID-SHARE-V2`, a zero byte and the canonical name. The result is read
as a big number and reduced modulo `p`.

```python
points = {}
for row in doc["registry"]:
    canonical = unicodedata.normalize("NFKC", row["raw_identity"])
    message = b"ORCHID-SHARE-V2\x00" + canonical.encode()
    digest = hmac.new(key, message, hashlib.sha256).digest()
    mask = int.from_bytes(digest, "big") % p
    points.setdefault(canonical, []).append((row["slot"], row["masked_share"] ^ mask))

for name in ("ORCHID", "orchid"):
    print(name, points[name])
```

```
ORCHID [(2, 31026779532308424287577472366298712313), (6, 138053578764123076767885573959887056485)]
orchid [(4, 156220796496308779520143282767260420465), (8, 11668816686983678637488136663946527479)]
```

Each pair is now two `(slot, share)` points. Note that the mask uses the
canonical name, so a wrong guess about which names match would give wrong
shares here.

## Step 4 - Two points make a line

The description says each operator's shares come from:

```text
f(slot) = secret + slope*slot   (mod p)
```

That is a straight line. `secret` is the value at slot zero, and `slope` is
how much the value grows per slot. One point is not enough to pin down a line,
but two are.

A small example with ordinary numbers: if a line passes through `(2, 11)` and
`(6, 23)`, it rises `12` over `4` slots, so the slope is `3`. Walking back two
slots from `(2, 11)` gives `11 - 3*2 = 5` at slot zero. The secret would be
`5`.

Our numbers work the same way, except everything is done modulo `p`, so the
division becomes a multiplication by the modular inverse (`pow(value, -1, p)`):

```text
slope  = (y2 - y1) / (x2 - x1)
secret = y1 - slope * x1
```

The transcript also gives a `secret_commitment`, a hash of the right secret,
so we can test both candidate pairs:

```python
def secret_at_zero(first, second):
    (x1, y1), (x2, y2) = first, second
    slope = (y2 - y1) * pow(x2 - x1, -1, p) % p
    return (y1 - slope * x1) % p


for name in ("ORCHID", "orchid"):
    secret = secret_at_zero(*points[name])
    check = hashlib.sha256(b"ORCHID-CHECK-V2\x00" + secret.to_bytes(16, "big"))
    print(
        name,
        secret.to_bytes(16, "big").hex(),
        check.hexdigest() == doc["secret_commitment"],
    )
```

```
ORCHID 6f153c08686972267d1894f5962a7642 True
orchid 6246bac95119005abb20743b7b078fec False
```

The uppercase `ORCHID` pair (slots 2 and 6) matches the commitment. The
lowercase pair is a real operator with a real secret, just not the one this
token was sealed with.

## Step 5 - Open the sealed token

The sealed token is base64. The flag is XORed with the SHA-256 of the 16-byte
secret, repeating the 32-byte hash when it runs out:

```python
secret = secret_at_zero(*points["ORCHID"])
seal_key = hashlib.sha256(secret.to_bytes(16, "big")).digest()
sealed = base64.b64decode(doc["sealed"])
print(bytes(c ^ seal_key[i % 32] for i, c in enumerate(sealed)).decode())
```

```
CYBLTZ2026{0n3_n4m3_7w0_r3g157rY_5l075}
```

## Flag

```text
CYBLTZ2026{0n3_n4m3_7w0_r3g157rY_5l075}
```

## Solve script

`sol/solve.py` does the same thing using only the Python standard library. It
takes the path to `orchid_transcript.json` as an optional argument;
`--rain-dir` and `--kopi-dir` point it at the folders holding the Part 2 and
Part 1 files.

```
$ python sol/solve.py orchid_transcript.json --rain-dir . --kopi-dir .
CYBLTZ2026{0n3_n4m3_7w0_r3g157rY_5l075}
```
