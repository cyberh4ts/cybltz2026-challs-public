# Packet Kueh

A courier's order went out as UDP wrappers, mixed with warming traffic, checksum-broken look-alikes and a wrapper from another order.

## Challenge Description

Category: Forensics

Seven wrappers crossed the wire, but not every one belongs to the courier's order. Recover the message inside the authentic wrappers.

The courier's assembly card reads: start with record ID 0 and follow each record's next field until 255 (END).

## Files

- `distrib/packet_kueh.pcap`: the captured traffic

No live service is required.

## Flag Configuration

The flag is baked into `distrib/packet_kueh.pcap`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{l4y3r5_b3f0r3_f1ll1nG}'
python sol/solve.py
```

Generation is deterministic. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- In Wireshark, filter for UDP frames containing `PKUEH|` and inspect the application payload rather than packet arrival order.
- CRC32 covers the bytes before the final pipe and checksum; reject failures before building an ID-to-next map from record zero.

## Author

Anonymous
