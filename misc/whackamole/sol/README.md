# Whack-a-Mole Writeup

## Overview

The game shows twelve photos. In most of them something was removed with a phone's AI eraser, and we have to point at where it used to be. Most rounds put a grid over the photo and we pick a square; three rounds have no grid and we tap the spot instead. Two of the twelve photos were never edited, and for those the right answer is the **Nothing erased** button. Scoring 10 or more out of 12 shows the flag.

There is no per-round feedback during the game, and a run that falls short of 10 only says so, without a score, so it pays to be careful on each photo.

## What the game tells us

The intro screen spells out the rules: choose the square that holds most of the edited area, some photos have no grid, and some may not be edited at all. The page loads its rounds from `/api/puzzles`, which is worth a look because it says how many answers each round wants:

```sh
$ curl -s http://<CHALLENGE_HOST>:22001/api/puzzles
{"puzzles": [{"src": "img/97e6d562f2bc.jpg", "cols": 3, "rows": 4, "picks": 1}, {"src": "img/62d9c65d5db3.jpg", "cols": 6, "rows": 5, "picks": 2}, {"src": "img/60f7e3345ab6.jpg", "cols": 5, "rows": 5, "picks": 1}, {"src": "img/c085484fe190.jpg", "mode": "point", "picks": 1}, {"src": "img/041290afdb25.jpg", "cols": 5, "rows": 5, "picks": 1}, {"src": "img/36836e81ea70.jpg", "cols": 5, "rows": 5, "picks": 1}, {"src": "img/e5c1281e7f96.jpg", "cols": 5, "rows": 6, "picks": 1}, {"src": "img/7493ab39dcf5.jpg", "cols": 3, "rows": 4, "picks": 2}, {"src": "img/2ab5f5731401.jpg", "mode": "point", "picks": 2}, {"src": "img/50a0b556682e.jpg", "mode": "point", "picks": 1}, {"src": "img/36d63ae5320b.jpg", "cols": 6, "rows": 5, "picks": 1}, {"src": "img/cfdba2dee1a4.jpg", "cols": 5, "rows": 6, "picks": 1}]}
```

Rounds 2 and 8 want two squares and round 9 wants two taps, so those photos had either two things erased or one thing big enough to cover two squares. The untouched photos also say `"picks": 1`, so this list can't tell us which ones are decoys.

The images have no EXIF data, so there's no editing software tag to read. We have to look at the pixels.

## Spotting the edits

Open each photo at full size (`/img/<name>.jpg`) and zoom in. AI erasers paint over an object with a guess of the background, and the guess is rarely perfect. Things to look for:

- **Broken patterns.** A regular texture like a waffle grid, wood grain or floor speckle that suddenly bends, blurs or repeats.
- **Leftover shadows and smudges.** The object goes, but its shadow or a faint outline often stays.
- **Areas that are too smooth.** Phone photos have fine sensor noise everywhere. Painted-in patches are often cleaner than their surroundings.
- **Suspicious empty space.** A blank patch in an otherwise cluttered scene.

Two of the photos (rounds 7 and 9) also have a faint "✦ AI-generated content" label in the bottom-left corner. That confirms they were edited, but it doesn't say where.

The hint points at FotoForensics. Its error level analysis (ELA) is the classic tool for spotting pasted-in areas. These photos were resized and re-saved before being served, which flattens most of the ELA signal, so I got more out of a simple noise map. It removes the image content and keeps only the fine grain, so smooth painted-in areas show up as dark patches:

```python
# noise.py: python3 noise.py photo.jpg out.png
import sys
from PIL import Image, ImageChops, ImageFilter

im = Image.open(sys.argv[1]).convert("L")
residual = ImageChops.difference(im, im.filter(ImageFilter.MedianFilter(3)))
residual.filter(ImageFilter.BoxBlur(6)).point(lambda v: min(255, v * 40)).save(
    sys.argv[2]
)
```

This makes rounds 1, 7 and 9 obvious: a dark, grainless patch in the middle of the waffle, the pavement and the bike-park floor. For the rest, careful zooming is enough.

## Round by round

Squares are numbered the way the game reads them out: row first, counted from the top, then column, counted from the left.

| Round | Photo                     | What was erased                                                                                                                            | Answer                                              |
| ----- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------- |
| 1     | Waffle with ice cream     | A second scoop on top. The waffle squares where it sat are warped and don't line up with the rest of the grid.                             | Row 2, column 2                                     |
| 2     | Book fair stall           | A red jacket draped over the chair on the left. The chair back now blends oddly into the books behind it.                                  | Row 2, column 2 and row 3, column 2                 |
| 3     | Bread display             | Nothing.                                                                                                                                   | Nothing erased                                      |
| 4     | Satay skewers in a bag    | The cup of peanut sauce at the front. The bag there is a smeary orange patch.                                                              | Tap the lower middle, about (55%, 67%) of the image |
| 5     | Bougainvillea             | A black and white butterfly. It left a washed-out, ghostly petal in the centre.                                                            | Row 3, column 3                                     |
| 6     | Café counter              | A stack of red paper cups on the wooden tray left of the coffee machine.                                                                   | Row 4, column 3                                     |
| 7     | Pavement by a glass door  | A cat lying on the ground. The floor speckle is blurred where it was.                                                                      | Row 3, column 3                                     |
| 8     | Poster wall               | A vinyl record and an Avril Lavigne poster. A wall covered in posters has a suspiciously bare patch in the middle.                         | Row 3, column 2 and row 3, column 3                 |
| 9     | Bike park                 | A folding bike hanging on the wall rack (upper right) and a white bike among the parked ones. Both spots are smooth, blurry floor or wall. | Two taps: about (80%, 42%) and (46%, 74%)           |
| 10    | Shelves with prints       | Nothing.                                                                                                                                   | Nothing erased                                      |
| 11    | Duck figures on a shelf   | A duck figure to the left of the iced drink. A faint smudge is left on the wood.                                                           | Row 3, column 2                                     |
| 12    | Shiba figure on a counter | A roll of tape beside the figure. The wood grain there is slightly soft. This is the hardest one.                                          | Row 5, column 4                                     |

Annotated copies of each edited photo, with the accepted square or tap area marked, are in [answers/](answers/), and the unedited originals are in [originals/](originals/). Comparing a pair side by side shows exactly what the eraser removed.

Rounds 3 and 10 are the decoys. Nothing in them looks out of place, and the noise map shows even grain all over. Since we only need 10 of 12, we can afford to get two rounds wrong, but it's better not to rely on that.

## Flag

Locking in the last round sends every answer to `/api/submit`. A passing run shows the score and the flag. With all twelve right:

```text
12 / 12
You earned the flag
CYBLTZ2026{wh4ck3d_th3_4i_3r4s3r}
```

## Solve script

`solve.py` submits the answers above straight to the API:

```sh
$ python3 sol/solve.py http://<CHALLENGE_HOST>:22001
score: 12 / 12
flag: CYBLTZ2026{wh4ck3d_th3_4i_3r4s3r}
```

Grid answers are cell indices counted from 0 at the top left (`row * cols + col`), and tap answers are `[x, y]` fractions of the image size.
