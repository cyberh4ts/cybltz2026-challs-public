# The Rain Has a Public Key

Part 2 of the series that starts with [Same Kopi, Different Cup](../same-kopi-different-cup/README.md). A weather station signs rainfall reports with Schnorr-style signatures. During a sensor fault, its two reports were signed with nonces that differ by a known amount, so subtracting their signature equations reveals the private signing key. The sealed receipt's key is derived from that private key together with the first 16 keystream bytes recovered in Part 1.

## Challenge Description

Category: Crypto

A weather station's dry-sensor fault may have changed more than its rainfall reports. Keep the public receipts from Same Kopi, Different Cup to open the seal.

The station's signing and sealing scheme:

```text
Signature: R = g^k mod p; s = (k + e*x) mod q.
Challenge bytes = UTF-8(message) || ASCII('|') || ASCII(decimal(R), no leading zeroes).
e = int.from_bytes(SHA256(challenge bytes).digest(), 'big') mod q; no newline is hashed.
Dry-sensor fault: k2-k1 = (rainfall2-rainfall1)*65537 mod q.
Legacy binding = first 16 bytes of the XOR keystream recovered from the known receipt in Same Kopi, Different Cup.
Receipt key = SHA256(ASCII(decimal(x)) || legacy binding).digest() (raw 32 bytes).
The sealed field is base64 of the flag bytes XORed with the repeating receipt key.
```

## Files

- `distrib/rain_reports.json`: the group parameters, the station's public key, two signed reports and the sealed receipt

No live service is required. The scheme above is published in the CTFd challenge description. Players also need `known_order.txt` and `receipts.txt` from Same Kopi, Different Cup, which this challenge lists as its prerequisite.

## Flag Configuration

The flag is baked into the `sealed` field of `distrib/rain_reports.json`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{dry_53n50R_w37_51gn47ur3}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. Run the unit tests with `python -m unittest test_distraction` from `src/`.

The seal depends on the `known=` receipt of Same Kopi, Different Cup. The generator, solver and tests read that handout from `../same-kopi-different-cup/distrib` by default (`--kopi-dir` overrides it), so regenerate this challenge if that receipt or its known order ever changes.

## Hints

- Recompute each report's challenge hash `e` from the exact message bytes and decimal `R`; both reports share the same private key `x`.
- Subtract the related signature equations, verify the recovered key against the public key, then bring forward Part 1's raw binding bytes.

## Author

Anonymous
