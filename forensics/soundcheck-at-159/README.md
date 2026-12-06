# Soundcheck at 1:59

A playable 1:59 WAV of a test tone whose RIFF metadata carries the flag. Ten `labl` records in a `LIST/adtl` chunk hold Base64 fragments keyed by cue ID. Only the `cue ` chunk's sample offsets give the performance order. The labl storage order, the cue storage order, numeric cue-ID order and a `LIST/INFO` "rehearsal ledger" all decode to garbage.

## Challenge Description

Category: Forensics

The 1:59 recording sounds like a test tone, but its cue display shows the chorus before the intro. Recover the message hidden in the WAV.

## Files

- `distrib/soundcheck.wav`: 8 kHz mono 8-bit PCM, 119 seconds, with `cue `, `LIST/adtl` and `LIST/INFO` chunks

No live service is required.

## Flag Configuration

The flag is baked into `distrib/soundcheck.wav`. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{cu3_7h3_r34L_ch0ru5}'
python sol/solve.py
```

Generation is deterministic and needs only the Python standard library. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- Walk the RIFF chunks in a hex editor, counting the pad byte after odd-sized chunks; a playable WAV can also carry `cue ` and `LIST/adtl` records.
- Each `labl` starts with a cue ID. Match those IDs to the sample offsets in the `cue ` records before joining the labels for Base64 decoding.

## Author

Anonymous
