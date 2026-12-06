# Infinite GPA Hack Writeup

## Overview

We get `hack.py`, a "GPA hack" that asks which module you want an A+ for, shows a loading bar, and announces success. The flag is in a base64 blob that the script decodes and passes to `exec`. Decode it yourself instead of running it.

## Running it (or not)

Running unknown code is a bad habit, but this one is short enough to read first. It only imports `base64`, `random`, `sys` and `time`. Most of it is ANSI colours, a module menu and a three-second fake progress bar:

```text
$ python3 hack.py
✦ INFINITE GPA HACK (unpatched)
─────────────────────────────────────────────
Select the module you want an A+ for:

  [1] INF1001 · Chudonomics
  [2] INF1002 · Scanlating Chinese Yuri and What It Means for B2B SAAS
  [3] INF1003 · Early Child Education w/ Palantir
  [4] INF1004 · Seven Habits of Highly Effective Prompters
  [5] INF1005 · Food Nutrition w/ the Foodgle Rat

YOUR SELECTION > 1

Targeting INF1001 — Chudonomics

✔ Done.

✔ SUCCESSFULLY HACKED! Check your GPA.
```

Nothing gets hacked. The interesting part is at the end of `main()`, after the loading bar:

```python
    loading_bar()
    exec(
        base64.b64decode(
            b"dHJ5OgogICAgaWYgb3BlbigiLi9mbGFnLnR4dCIpLnJlYWQoKSA9PSAiQ1lCTFRaMjAyNntpbmYxbjF0M19ncDRfZ2wxdGNofSI6IHByaW50KCJUaGF0J3MgdGhlIGNvcnJlY3QgZmxhZyEiKTsgc3lzLmV4aXQoMCkKZXhjZXB0OgogICAgcGFzcwo="
        ).decode()
    )
```

`exec` on a base64 string is the classic way to hide code from someone skimming a script.

## Decoding the payload

Don't swap `exec` for `print` and run the script. Just decode the string:

```text
$ grep -o '"dHJ5[^"]*"' hack.py | tr -d '"' | base64 -d
try:
    if open("./flag.txt").read() == "CYBLTZ2026{inf1n1t3_gp4_gl1tch}": print("That's the correct flag!"); sys.exit(0)
except:
    pass
```

The hidden code is a flag checker that compares `./flag.txt` with the hardcoded flag. If you create a `flag.txt` with that exact content, the script does print `That's the correct flag!`, but it still ends with "SUCCESSFULLY HACKED!". The bare `except:` also catches the `SystemExit` raised by `sys.exit(0)`, so the script never exits early.

## Flag

```text
CYBLTZ2026{inf1n1t3_gp4_gl1tch}
```

## Solve script

`solve.py` pulls the blob out of `hack.py` with a regex and decodes it without running anything:

```sh
python3 sol/solve.py distrib/hack.py
```
