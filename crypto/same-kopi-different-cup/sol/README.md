# Same Kopi, Different Cup Writeup

## Overview

We get a few encrypted kopitiam receipts, plus the original text of one of
them. The terminal encrypted every receipt with the same secret bytes. Because
we know what one receipt says, we can work out those secret bytes and use them
to read the midnight receipt, which is the flag.

## The handout

```
$ cat known_order.txt
ORDER|table=07|drink=kopi-o-kosong|status=paid|
$ cat receipts.txt
known=dce0ba2436ebedcb7eb6fddfd0ddd7e4c991b9b36ac2fc7e3fc8b981edc1696efdd5821210f6eddf6fe7e883898ed7
morning=dce0ba2436ebedcb7eb6fddfd0d9d7e4c991b9b36addf6667b86aadff2cf6e74e08f8e000df3e5
noon=dce0ba2436ebedcb7eb6fddfd1dbd7e4c991b9b36ac4fa623999a5d8e7da6f72aec4910800eb
midnight=d0ebbc2d30cdab9a2eece3d7d48798df8ecfe6bb3cf6fd3d21baa49fe59d2b71c7cf
```

- `receipts.txt` has four encrypted receipts, written as hex (two hex digits
  are one byte).
- `known_order.txt` is the readable text of the receipt labelled `known`.
- The receipt we want to read is `midnight`.

## Step 1 - Notice the pattern

Look at how the first three receipts start:

```text
known=   dce0ba2436ebedcb7eb6fddf d0dd...
morning= dce0ba2436ebedcb7eb6fddf d0d9...
noon=    dce0ba2436ebedcb7eb6fddf d1db...
```

The first 24 hex digits (12 bytes) are identical. The known order begins with
`ORDER|table=`, which is exactly 12 characters. So these receipts are probably
all orders that start with `ORDER|table=`, and they only start to differ at the
table number.

That is a big clue. Good encryption would make each receipt look completely
different. Here, the same letter in the same position always becomes the same
encrypted byte. The simplest way that happens is:

- the terminal has a list of secret bytes (a _keystream_);
- it combines byte 1 of the receipt with secret byte 1, byte 2 with secret
  byte 2, and so on, using XOR;
- it starts again from secret byte 1 for every receipt.

This reuse is the "something" the description says the terminal reused.

## Step 2 - Why reuse breaks it

XOR has a handy property: it undoes itself.

```text
message XOR secret    = encrypted
encrypted XOR message = secret
```

So if we know a message and its encrypted form, XORing them gives the secret
bytes. We have exactly that pair: `known_order.txt` and the `known` receipt.

Try the first three bytes by hand. The known order starts with `O`, `R`, `D`
and the `known` receipt starts with `dc`, `e0`, `ba`:

| Position | Message byte | Encrypted byte | Message XOR encrypted |
| -------- | ------------ | -------------- | --------------------- |
| 1        | `O` = `4f`   | `dc`           | `93`                  |
| 2        | `R` = `52`   | `e0`           | `b2`                  |
| 3        | `D` = `44`   | `ba`           | `fe`                  |

So the secret bytes begin `93 b2 fe`. Now use them on the `midnight` receipt,
which starts with `d0`, `eb`, `bc`:

| Position | Encrypted byte | Secret byte | Encrypted XOR secret |
| -------- | -------------- | ----------- | -------------------- |
| 1        | `d0`           | `93`        | `43` = `C`           |
| 2        | `eb`           | `b2`        | `59` = `Y`           |
| 3        | `bc`           | `fe`        | `42` = `B`           |

`CYB`, the start of the flag format. The idea works; the rest is doing the
same thing for every byte.

## Step 3 - Recover all the secret bytes

One detail before scripting it: the two inputs must be the same length.

```
$ wc -c known_order.txt
48 known_order.txt
$ grep '^known=' receipts.txt | cut -d= -f2 | tr -d '\n' | wc -c
94
```

The receipt is 94 hex digits, which is 47 bytes. The text file is 48 bytes
because it ends with a newline. The newline is not part of the order, so we
strip it.

```python
known = open("known_order.txt", "rb").read().rstrip(b"\r\n")
receipts = dict(line.split("=", 1) for line in open("receipts.txt").read().split())

known_ct = bytes.fromhex(receipts["known"])
print(len(known), len(known_ct))

keystream = bytes(p ^ c for p, c in zip(known, known_ct))
print(keystream.hex())
```

```
47 47
93b2fe61649799aa1cda98e2e0eaab80bbf8d7d857a9930e56e5d6ac86ae1a0193b2fe61649799aa1cda98e2e0eaab
```

Two things to watch for here:

- `bytes.fromhex` turns the hex text into real bytes. XORing the hex
  characters themselves gives nonsense.
- The result starts with `93b2fe`, matching what we worked out by hand.

We now have 47 secret bytes.

## Step 4 - Read the midnight receipt

The `midnight` receipt is 68 hex digits, so 34 bytes. We have 47 secret bytes,
which is more than enough. XOR each receipt with the secret bytes, starting
from the first one:

```python
for label, value in receipts.items():
    plain = bytes(c ^ k for c, k in zip(bytes.fromhex(value), keystream))
    print(f"{label:10}{plain.decode()}")
```

```
known     ORDER|table=07|drink=kopi-o-kosong|status=paid|
morning   ORDER|table=03|drink=teh-c|status=paid|
noon      ORDER|table=11|drink=milo|status=void|
midnight  CYBLTZ2026{54m3_571ck_n3w_r3c31pT}
```

- `known` decrypts back to the known order, so the secret bytes are right.
- `morning` and `noon` are ordinary orders, as guessed in Step 1.
- `midnight` is the flag.

## Flag

```text
CYBLTZ2026{54m3_571ck_n3w_r3c31pT}
```

## Solve script

`sol/solve.py` does the same thing using only the Python standard library. It
takes the handout directory as an optional argument and prints the midnight
receipt; `--all` prints every receipt.

```
$ python sol/solve.py
CYBLTZ2026{54m3_571ck_n3w_r3c31pT}
```
