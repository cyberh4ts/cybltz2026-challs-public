# Singlish as a Service

A station kiosk encodes announcements as a stream of short code tokens, one token per phrase fragment. Paired plain/code phrase cards leak the codebook, including retired cards with outdated spellings.

## Challenge Description

Category: Crypto

A station kiosk turned familiar phrases into tiny tokens. The morning and evening cards survived; recover the missing midnight announcement.

## Files

- `distrib/phrase_cards.txt`: paired PLAIN/CODE phrase cards
- `distrib/midnight.sas`: the encoded midnight announcement

No live service is required.

## Flag Configuration

The flag is baked into both handout files. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{d0n7_pL4y_pL4y}'
python sol/solve.py
```

Generation is deterministic. Run the unit tests with `python -m unittest test_distraction` from `src/`.

## Hints

- Treat each pipe-delimited card entry as one token; substituting individual letters will misalign the midnight stream.
- Build the code-to-plain mapping from current cards, then expand the midnight tokens in order and join without pipe characters.

## Author

Anonymous
