# Off by One Writeup

## Overview

We get two ECDSA signatures over P-256 with SHA-256, plus a ciphertext that is the flag XORed with the private key. The nonces really are never reused, but the second one is just the first one plus 1. That relationship is enough to solve for the private key with a bit of algebra.

## The handout

`distrib.txt` has two messages, their signatures `(r, s)` and the ciphertext:

```text
m1 = This is message 1
r1 = 84918391022880580917404599665324292434691745381102244941556045001372735351319
s1 = 87741392621874592924723018144529307098849418024912183482695319500250268744009
m2 = This is message 2
r2 = 34231198634407520436945515392215999690091853063969785984537880200814831292997
s2 = 53371404715937007600535556326097711593280131994602709883282028166572336213092
ciphertext = 2b6612d7406f3a21d64291885994eaec3502845602262323d33cfb46bf1ad0b1
```

The two `r` values differ, so this isn't the classic repeated-nonce bug. The ciphertext is 32 bytes, the same size as a P-256 private key.

## Writing out the equations

An ECDSA signature with nonce `k`, private key `d`, message hash `h` and curve order `n` satisfies

```text
s = k⁻¹ (h + r·d)  (mod n)    →    s·k = h + r·d  (mod n)
```

With random nonces, every signature adds a new unknown `k`, so the key stays hidden. Here the title and description suggest the nonces are "off by one". If the second nonce is `k + 1`, the two signatures give:

```text
s1·k       = h1 + r1·d
s2·(k + 1) = h2 + r2·d
```

That's two linear equations in two unknowns, `k` and `d`. From the first, `k = (h1 + r1·d) / s1`. Substitute into the second and multiply through by `s1`:

```text
s2·(h1 + r1·d) + s1·s2 = s1·h2 + s1·r2·d
d·(s2·r1 - s1·r2)      = s1·h2 - s2·h1 - s1·s2
d = (s1·h2 - s2·h1 - s1·s2) · (s2·r1 - s1·r2)⁻¹  (mod n)
```

`h1` and `h2` are the SHA-256 digests of the messages read as big-endian integers (P-256's order is 256 bits, so no truncation is needed), and `n` is the P-256 group order.

## Recovering the key and the flag

A few lines of Python do the math and XOR the 32-byte key against the ciphertext:

```sh
$ python3 solve.py
d = 0x683f509b14350811e474eac636e0b5bf5a5dd6376c424c4e8c729428dc7fa3cc
CYBLTZ2026{Not_So_Random_Nonces}
```

Getting readable text out is a good sign the guess about `k + 1` was right. With a wrong relationship, the XOR would just give noise.

## Flag

```text
CYBLTZ2026{Not_So_Random_Nonces}
```

## Solve script

`solve.py` uses only the standard library. It reads `distrib/distrib.txt` by default, or a path given as the first argument:

```sh
python3 sol/solve.py distrib/distrib.txt
```
