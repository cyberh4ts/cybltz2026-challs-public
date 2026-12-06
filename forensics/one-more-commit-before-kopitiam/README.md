# One More Commit Before Kopitiam

A Git bundle whose incident-note branch was stripped from the header. The sealed commit still travels in the pack, and a build receipt gives its abbreviated object ID.

## Challenge Description

Category: Forensics

An incident note vanished with its Git branch. A build receipt still points to something the visible history cannot reach.

## Files

- `distrib/kopitiam.bundle`: the Git bundle (only `main` is advertised)
- `distrib/build_receipt.txt`: the abbreviated object ID of the sealed commit

No live service is required.

## Flag Configuration

The flag is baked into `distrib/kopitiam.bundle`, and the receipt's object ID depends on it. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python src/generate.py --flag 'CYBLTZ2026{r3fL0g_b3f0r3_br34kf457}'
```

Generation needs `git` on `PATH`. It ignores your global and system git config, so commit signing or hooks can't leak into the handout, and it's deterministic. Run the unit tests with `python -m unittest test_distraction` from `src/`, and see `sol/README.md` to confirm the receipt resolves the new flag.

## Hints

- Unbundle the Git evidence into a scratch repository and inspect the object ID printed on the build receipt.
- Use `git fsck --no-reflogs --unreachable` and `git show <id>`; an object need not have a surviving branch name.

## Author

Anonymous
