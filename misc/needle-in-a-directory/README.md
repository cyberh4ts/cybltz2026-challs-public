# Needle in a Directory

## Challenge Description

Category: Misc

Somewhere inside this archive lies a single file with the flag, buried under layers of nested, individually password-protected zip files.

**Warning: This archive may contain a zip bomb! Extract at your own risk.**

## Files

- `distrib/chall.zip`: the nested, password-protected archive

No wordlist is provided. Every password comes from the top of `rockyou.txt`; players are expected to reach for it themselves. `src/rockyou3000.txt` (the first 3000 rockyou entries) is the organizer copy used to build the archive and is not distributed.

**Caution:** the archive contains an intentional zip bomb with 8 GiB of uncompressed data. Check each nested archive's uncompressed size before extracting it; the solver skips archives over 500 MB.

## Flag Configuration

The flag is set in `src/build.py` (`FLAG`) and `challenge.yml`; keep them in sync with `REAL_FLAG` in `sol/test.py`. To rebuild the handout:

```sh
python3 src/build.py --passwords src/rockyou3000.txt --output distrib/chall.zip
```

`python3 sol/test.py -v` builds a throwaway archive without the bomb and solves it end to end.

## Hints

- Are there any dictionary-attack tools that work well here? Better ask my friend John.
- Every archive uses a different password from the same wordlist. Can you automate cracking and extraction?

## Author

@lgf2111
