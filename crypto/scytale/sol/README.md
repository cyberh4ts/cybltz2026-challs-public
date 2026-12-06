# Scytale Writeup

## Overview

The challenge is a small point-and-click game. We search two rooms for three message strips and three rods, then wrap each strip around a rod at the workbench. A scytale is one of the oldest transposition ciphers: the message is written along a rod with a strip wound around it, and only a rod of the same thickness lines the letters back up. Each strip only makes sense on one rod, and the three readable messages give a location, a time and a password to submit.

## Collecting the pieces

Pressing PLAY drops us in the courier's study. We can walk around with WASD, the arrow keys or by clicking the floor, and anything that opens has an "Inspect" button. In the study:

- the wall picture hides **rod B**
- the desk drawer holds **strip 1**
- the wooden chest holds **rod C**

The doorway leads to the storeroom, which has the rest:

- the courier satchel holds **strip 2**
- the wooden barrel holds **rod A**
- the supply crate holds **strip 3**

Once the counter reads 6 / 6, the game tells us to take everything to the study workbench.

## Matching strips to rods

At the workbench we can place one rod and one strip at a time. The strip winds around the rod and we read the letters lined up along it, starting from the small marker over the first letter, then rotate the rod forward to read the next line.

With the wrong rod, every line is junk. Strip 1 on rod A, for example, starts `TLCECIETT`. The fastest approach is to try all nine combinations and keep the three that read as English. Rod thickness is the key: rods with more letters per turn give shorter lines, and only the right count makes the words line up.

You can also do this off the page. The strip texts are in the game's JavaScript, and wrapping a strip on a rod that holds `D` letters per turn just means the first line along the rod is letters `0, D, 2D, ...`, the next line is `1, D+1, 2D+1, ...`, and so on:

```python
strips = {
    "1": "TTAHLWHICEOEENEOCRMGILKXEPSDTXELTCOX",
    "2": "ADERWRRAAIIFVTTEFEAORTRDNTAIHRNEKECXPOXMUXARXNIX",
    "3": "TRNIHDSEEIARSSYAESITCITTRLTHEVOETETMPRHEAFEESACTSLOIWCUNOORG",
}
for name, text in strips.items():
    for d in (3, 4, 6):
        print(name, d, " | ".join(text[i::d] for i in range(d)))
```

```text
1 3 THHEEOMLEDEC | TLIONCGKPTLO | AWCEERIXSXTX
1 4 TLCECIETT | TWENRLPXC | AHOEMKSEO | HIEOGXDLX
1 6 THEMEE | TINGPL | ACEIST | HEOLDC | LOCKTO | WERXXX
2 3 ARRIVEATNINEPMAN | DWAITFORTHECOURI | ERAFTERDARKXXXXX
2 4 AWAVFRNHKPUX | DRITETTREOXN | ERITARANCXAI | RAFEODIEXMRX
2 6 ARVANNPA | DATOTEOR | EATRAKXX | RIETIEMN | WIFRHCUI | RFEDRXXX
3 3 TISISAIIRHOEPEEASIUO | RHEASETTLEETRAECLWNR | NDERYSCTTVTMHFSTOCOG
3 4 THESECRETPASSWO | RDISSILVERFALCO | NSAYITTOTHECOUR | IERATTHEMEETING
3 6 TSSIROPESU | RESTLERELN | NEYCTTHSOO | IIAIHEEAIO | HAETETACWR | DRSTVMFTCG
```

The readable pairs are strip 1 + rod B (6 per turn), strip 2 + rod C (3 per turn) and strip 3 + rod A (4 per turn). The trailing `X`s are padding.

## The three messages

Strip 1 on rod B:

```text
THE MEETING PLACE IS THE OLD CLOCK TOWER
```

Strip 2 on rod C:

```text
ARRIVE AT NINE PM AND WAIT FOR THE COURIER AFTER DARK
```

Strip 3 on rod A:

```text
THE SECRET PASSWORD IS SILVER FALCON SAY IT TO THE COURIER AT THE MEETING
```

So the location is the old clock tower, the time is nine PM and the password is silver falcon.

## Submitting

The answer box asks for location / time / password, and says case, spaces and punctuation don't matter. Entering `OLD CLOCK TOWER / NINE PM / SILVER FALCON` and pressing CHECK shows the "CODE CRACKED!" screen with the flag. The form just posts JSON to `/api/verify`, so curl works too:

```sh
$ curl -s -H 'Content-Type: application/json' -d '{"answer":"OLD CLOCK TOWER / NINE PM / SILVER FALCON"}' http://<CHALLENGE_HOST>:22000/api/verify
{"flag":"CYBLTZ2026{Scytale_R0ds!Unwrap#42}"}
```

`9 PM` works as well. Leaving out part of the location gets a nudge instead:

```sh
$ curl -s -H 'Content-Type: application/json' -d '{"answer":"CLOCK TOWER / NINE PM / SILVER FALCON"}' http://<CHALLENGE_HOST>:22000/api/verify
{"message":"Not quite. Check all three clues and try again."}
```

## Flag

```text
CYBLTZ2026{Scytale_R0ds!Unwrap#42}
```
