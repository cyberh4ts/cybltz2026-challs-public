# The Packet That Took the Stairs

An IPv4 fragmentation challenge, part 2 of the set that starts with [94 Seconds Earlier](../94-seconds-earlier/README.md). Fourteen maintenance hosts each send one `STAIR1` record through a tunnel that splits it into 8-byte fragments, all of them using the same IPv4 ID and arriving out of order and interleaved. Reassembling by source, destination, protocol and ID gives fourteen records with fourteen different receipts. The incident ID, desk start time and duration from Part 1 narrow them to six near-identical ones, and only one of those six passes the CRC-32 at the end of the record. Its `receipt` is the flag.

The records cover five incidents from the Part 1 desk table. Each incident has one record as sent and at least one damaged copy (five for the genuine incident), whose receipt has two characters swapped for look-alikes and whose CRC no longer matches. Neither Part 1 alone nor the CRC alone is enough: the first leaves six candidates, the second leaves five.

## Challenge Description

Category: Forensics

A maintenance command crossed a low-MTU tunnel in pieces. Use the corrected incident time from 94 Seconds Earlier to recover its receipt.

## Files

- `distrib/stairs.pcap`: the tunnel capture (313 packets)

No live service is required. The description deliberately gives only the scenario: the record format, including its `crc32` field, is there to be read once a datagram is reassembled.

The capture also holds one unfragmented `STAIR1` record for the same incident. It is the only receipt a `strings` scan shows in full, but it never crossed the tunnel in pieces and it acknowledges a `READINESS_CHECK`, not the blackout test.

`challenge.yml` requires 94 Seconds Earlier, so that challenge has to be on CTFd before this one is synced.

## Flag Configuration

The flag is the `receipt` field of the genuine record in `distrib/stairs.pcap`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{fr4gm3n75_74k3_7h3_5741rS}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. The incident values (`7319`, `1782902525000`, `94000`) and the other four incidents are shared with 94 Seconds Earlier and must change together with it; a unit test compares the records with that challenge's desk table. The flag needs at least four characters from `5S7T3E4A1I0O` inside the braces so the damaged copies can be made. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- Every maintenance host uses the same IPv4 ID. A datagram is identified by source, destination, protocol and ID together; Wireshark reassembles on all four.
- Several reassembled records match the incident from Part 1. Compute CRC-32 over the bytes before `|crc32=` for each; only one is intact.

## Author

Anonymous
