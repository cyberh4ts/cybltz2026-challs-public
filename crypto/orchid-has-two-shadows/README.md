# Orchid Has Two Shadows

Part 3 of the series that starts with [Same Kopi, Different Cup](../same-kopi-different-cup/README.md) and continues with [The Rain Has a Public Key](../rain-has-a-public-key/README.md). A share registry stores each operator's name as raw text, but shares belong to the operator's NFKC-normalized identity, so fullwidth `ＯＲＣＨＩＤ` and plain `ORCHID` are two shares of one degree-one polynomial. The shares are masked with the Part 2 receipt key. Unmasking the two shares, interpolating at slot zero and checking the commitment gives the secret that opens the sealed token. A second colliding pair (lowercase `orchid` and fullwidth lowercase `ｏｒｃｈｉｄ`) is a different operator whose secret fails the commitment.

## Challenge Description

Category: Crypto

An Orchid operator appears twice in a signed share registry. Keep the public handouts from Same Kopi, Different Cup and The Rain Has a Public Key to recover the token.

**Orchid share protocol**

- Each operator has an independent degree-one polynomial `f(slot) = secret + slope*slot mod p`, where `p` is `modulus`.
- The registry assigns each raw UTF-8 identity a new slot. The gateway authenticates operators by their Unicode-normalized (canonical) identity, so only shares with the same canonical identity belong to the same polynomial.
- The share-wrap key is the 32 raw bytes of the receipt key from The Rain Has a Public Key: `SHA256(ASCII(decimal(signing x)) || first 16 raw keystream bytes from the Same Kopi, Different Cup known receipt).digest()`.
- For each record, message bytes = `ASCII('ORCHID-SHARE-V2') || 0x00 || UTF-8(canonical identity)`. `HMAC-SHA256(key=share-wrap key, message=message bytes)` produces a raw digest. Interpret it as a big-endian integer, reduce mod p, and integer-XOR that mask with `masked_share` to recover the share.
- For the target secret, `SHA256(ASCII('ORCHID-CHECK-V2') || 0x00 || secret.to_bytes(16, 'big')).hexdigest()` equals `secret_commitment`.
- The sealed token is base64 of the UTF-8 flag bytes repeating-XORed with `SHA256(secret.to_bytes(16, 'big')).digest()`.

## Files

- `distrib/orchid_transcript.json`: the modulus, eight registry rows with masked shares, the secret commitment and the sealed token

No live service is required. The protocol above is published in the CTFd challenge description. Players also need `rain_reports.json` from The Rain Has a Public Key (this challenge's prerequisite) and `known_order.txt` and `receipts.txt` from Same Kopi, Different Cup.

## Flag Configuration

The flag is baked into `distrib/orchid_transcript.json` (the polynomials are derived from it). To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{0n3_n4m3_7w0_r3g157rY_5l075}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. Run the unit tests with `python -m unittest test_distraction` from `src/`.

The share masks depend on the Part 2 receipt key. The generator, solver and tests rebuild it from `../rain-has-a-public-key/distrib` and `../same-kopi-different-cup/distrib` by default (`--rain-dir` and `--kopi-dir` override them), so regenerate this challenge if either earlier handout changes its signing key or known receipt.

## Hints

- Group registry rows by NFKC-normalized identity without casefolding; different printed names can belong to one operator.
- Two shares of one operator are two points on a line: slope = (y2-y1)/(x2-x1) mod p and secret = y1 - slope\*x1 mod p. More than one pair of names collides; only one secret matches the commitment.

## Author

Anonymous
