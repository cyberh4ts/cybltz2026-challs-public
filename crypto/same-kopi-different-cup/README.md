# Same Kopi, Different Cup

A kopitiam terminal encrypts every receipt by XORing it with the same keystream, restarted from the first byte each time. One receipt's plaintext is known, so XORing it with its ciphertext recovers the keystream, which then decrypts the midnight receipt.

## Challenge Description

Category: Crypto

A kopitiam terminal reused something across encrypted receipts. Recover the midnight order from the known order and its matching receipt.

## Files

- `distrib/known_order.txt`: the plaintext of one order
- `distrib/receipts.txt`: four hex-encoded encrypted receipts, labelled `known`, `morning`, `noon` and `midnight`

No live service is required.

## Flag Configuration

The flag is baked into the `midnight=` line of `distrib/receipts.txt`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{54m3_571ck_n3w_r3c31pT}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. Run the unit tests with `python -m unittest test_distraction` from `src/`.

The known order is 47 bytes, so a flag longer than that would no longer be fully covered by the recovered keystream.

## Hints

- Hex-decode `known=` and XOR it with the exact bytes of `known_order.txt`; remove only the file's final newline.
- Apply the recovered stream from offset zero to `midnight=`, not a morning or noon receipt, and do not cycle beyond known bytes.

## Author

Anonymous
