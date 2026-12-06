# Singlish as a Service Writeup

## Overview

We get two text files: `phrase_cards.txt` and `midnight.sas`. The kiosk doesn't encrypt letter by letter; it swaps whole phrase fragments for two-character tokens. The cards give us known plaintext/code pairs, so the job is to rebuild the codebook and use it on the midnight message.

## Reading the cards

```sh
cat phrase_cards.txt
```

```text
CARD 0 (RETIRED) PLAIN: play
CARD 0 (RETIRED) CODE:  P7
CARD 1 PLAIN: d0n7|pL4y
CARD 1 CODE:  K2|P7
CARD 2 PLAIN: CYBLTZ2026{|pL4y|}
CARD 2 CODE:  L4|P7|R9
CARD 3 PLAIN: d0n7|_|pL4y
CARD 3 CODE:  K2|SP|P7
CARD 4 (RETIRED) PLAIN: dont|play
CARD 4 (RETIRED) CODE:  K2|P7
```

Each card is a PLAIN line and a CODE line, and both are split on `|`. Lining the pieces up by position gives one token per fragment. Card 3, for example, says `K2` is `d0n7`, `SP` is `_`, and `P7` is `pL4y`. Note that a whole fragment like `CYBLTZ2026{` is a single token (`L4`), so trying to work out a per-letter substitution goes nowhere.

Going through the current cards (1 to 3) gives this table:

| Token | Plain         |
| ----- | ------------- |
| `L4`  | `CYBLTZ2026{` |
| `K2`  | `d0n7`        |
| `SP`  | `_`           |
| `P7`  | `pL4y`        |
| `R9`  | `}`           |

Cards 1, 2 and 3 all agree that `P7` is `pL4y`.

## The retired cards

Cards 0 and 4 disagree: they say `P7` is `play` and `K2` is `dont`. Both are marked `RETIRED`, so they're old spellings that cards 1 to 3 have replaced. They sit at the top and bottom of the file, so whether you keep the first spelling you see for each token or let later cards overwrite earlier ones, you end up with a wrong flag:

```text
CYBLTZ2026{d0n7_play_play}
CYBLTZ2026{dont_play_play}
```

Use only the current cards.

## Expanding the midnight message

```sh
cat midnight.sas
```

```text
L4|K2|SP|P7|SP|P7|R9
```

Seven tokens. Swapping each one using the table:

```text
L4          K2    SP  P7    SP  P7    R9
CYBLTZ2026{ d0n7  _   pL4y  _   pL4y  }
```

Join them with no separators to get the flag. You can do it by hand, or with a few lines of Python run next to the files:

```python
book = {"L4": "CYBLTZ2026{", "K2": "d0n7", "SP": "_", "P7": "pL4y", "R9": "}"}
tokens = open("midnight.sas").read().strip().split("|")
print("".join(book[t] for t in tokens))
```

```text
CYBLTZ2026{d0n7_pL4y_pL4y}
```

The `.strip()` matters: the file ends with a newline, and without it the last token would be `R9\n`, which isn't in the table.

## Flag

```text
CYBLTZ2026{d0n7_pL4y_pL4y}
```

## Solve script

`solve.py` builds the codebook from the current cards, skipping anything marked `RETIRED`, and expands `midnight.sas`, using only the Python standard library. Pass it the folder that holds the two handout files:

```sh
python3 sol/solve.py distrib
```
