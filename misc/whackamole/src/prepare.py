"""One-time build step: turn the photo pairs into served images + answers.

Run locally (needs Pillow + numpy):  python src/prepare.py
Inputs: edited + decoy photos in src/raw/, unedited originals in sol/originals/.
Outputs:
  src/static/img/<hash>.jpg   metadata-free, resized edited photos (named by content hash,
                              so a rebuild never hits a stale browser cache)
  src/answers.json            correct cell(s) or click area per photo (server-side only)
  sol/answers/round<NN>_<photo>.jpg   edited photo with grid + correct cell(s) to press,
                                      or the accepted click area for point rounds
"""

import hashlib
import io
import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

SRC = Path(__file__).resolve().parent
RAW = SRC / "raw"
SOL = SRC.parent / "sol"
ORIGINALS = SOL / "originals"
ANSWER_RENDERS = SOL / "answers"
SERVE_LONG_SIDE = 1600
DIFF_THRESHOLD = 40
# Point rounds: the edit area is found on a MASK_WIDTH-wide diff, then grown by
# PROXIMITY (fraction of the image width) so a click near the edge still counts.
MASK_WIDTH = 150
MASK_THRESHOLD = 12
PROXIMITY = 0.03

# Play order: easiest first. (edited, original, cols, rows, squares to press)
# Squares to press is either N, meaning the N most-changed cells (N > 1 for several
# objects or one big one), or an explicit list of (row, col) cells, counted from 0.
# Point rounds have no grid (cols=rows=None, squares="point", or ("point", K) for K
# separate spots): the player clicks once per spot, and each click must land on or near
# a different spot. Spots are the K biggest changed regions.
# Decoys are untouched photos (original=None, N=0): the right answer is to pick nothing.
PAIRS = [
    ("2.JPG", "2_original.JPG", 3, 4, 1),  # ice cream scoop
    ("9.JPG", "9_original.JPG", 6, 5, 2),  # jacket on chair (spans two squares)
    ("untouched.JPG", None, 5, 5, 0),  # decoy: bread display
    ("1.JPG", "1_original.JPG", None, None, "point"),  # sauce packet
    ("7.JPG", "7_original.JPG", 5, 5, 1),  # butterfly
    ("8.JPG", "8_original.JPG", 5, 5, 1),  # stack of paper cups
    ("4.jpg", "4_original.jpg", 5, 6, 1),  # cat
    ("5.JPG", "5_original.JPG", 3, 4, 2),  # vinyl record + poster
    (
        "10.jpg",
        "10_original.jpg",
        None,
        None,
        ("point", 2),
    ),  # hanging bike + white bike
    ("untouched_2.JPG", None, None, None, "point"),  # decoy: shelf and prints
    ("3.JPG", "3_original.JPG", 6, 5, 1),  # duck figure
    ("6(hard).JPG", "6_original.JPG", 5, 6, 1),  # tape roll
]


def load(path):
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def align(edited, original):
    """Crop the original to the edited photo's frame when the editor trimmed a few pixels."""
    if original.size == edited.size:
        return original
    e = np.asarray(edited.convert("L"), float)[::4, ::4]
    o = np.asarray(original.convert("L"), float)
    eh, ew = edited.height, edited.width
    _, dx, dy = min(
        (np.median(np.abs(e - o[y : y + eh : 4, x : x + ew : 4])), x, y)
        for y in range(original.height - eh + 1)
        for x in range(original.width - ew + 1)
    )
    return original.crop((dx, dy, dx + ew, dy + eh))


def changed_per_cell(edited, original, cols, rows):
    w = 400
    h = round(w * edited.height / edited.width)
    a = np.asarray(edited.convert("L").resize((w, h)), float)
    b = np.asarray(original.convert("L").resize((w, h)), float)
    ys, xs = np.nonzero(np.abs(a - b) > DIFF_THRESHOLD)
    counts = np.zeros((rows, cols), int)
    np.add.at(counts, (ys * rows // h, xs * cols // w), 1)
    return counts


def _flood(m, seeds):
    """Cells reachable from seeds through True cells of m (4-connected)."""
    h, w = m.shape
    seen = np.zeros(m.shape, bool)
    q = deque(p for p in seeds if m[p])
    for p in q:
        seen[p] = True
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                q.append((ny, nx))
    return seen


def click_areas(edited, original, spots):
    """[(edit area, accepted click area)] per spot, as boolean masks MASK_WIDTH wide."""
    w = MASK_WIDTH
    h = round(w * edited.height / edited.width)

    def lum(im):
        return np.asarray(im.resize((w, h), Image.BOX).convert("L"), float)

    m = Image.fromarray(
        (np.abs(lum(edited) - lum(original)) > MASK_THRESHOLD).astype(np.uint8) * 255
    )
    m = (
        np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)))
        > 0
    )
    # Keep the biggest blobs (drops stray noise), then fill their holes.
    blobs = []
    left = m.copy()
    while left.any():
        part = _flood(left, [tuple(np.argwhere(left)[0])])
        left &= ~part
        blobs.append(part)
    blobs.sort(key=lambda b: b.sum(), reverse=True)
    border = [(y, x) for y in range(h) for x in (0, w - 1)] + [
        (y, x) for x in range(w) for y in (0, h - 1)
    ]
    r = max(1, round(PROXIMITY * w))
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    areas = []
    for blob in blobs[:spots]:
        edit = ~_flood(~blob, border)
        padded = np.pad(edit, r)
        accept = np.zeros(edit.shape, bool)
        for dy, dx in zip(*np.nonzero(yy**2 + xx**2 <= r * r)):
            accept |= padded[dy : dy + h, dx : dx + w]
        areas.append((edit, accept))
    return areas


def render_click_area(img, areas, out):
    """Edited photo with the accepted click areas in red and the edits themselves outlined."""
    img = img.convert("RGBA")
    size = img.size
    edit = np.any([e for e, _ in areas], axis=0)
    accept = np.any([a for _, a in areas], axis=0)
    a = Image.fromarray(accept.astype(np.uint8) * 255).resize(size, Image.NEAREST)
    e = Image.fromarray(edit.astype(np.uint8) * 255).resize(size, Image.NEAREST)
    outline = e.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(5))
    overlay = Image.new("RGBA", size, (255, 40, 40, 0))
    overlay.putalpha(a.point(lambda v: 70 if v else 0))
    img = Image.alpha_composite(img, overlay)
    img.paste((255, 40, 40, 255), mask=outline)
    img.convert("RGB").save(out, "JPEG", quality=80)


def render_answer(img, cols, rows, answers, out):
    """Edited photo with the grid drawn on and the square(s) to press filled in red."""
    img = img.convert("RGBA")
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cw, ch = img.width / cols, img.height / rows
    for k in range(1, cols):
        draw.line(
            [(k * cw, 0), (k * cw, img.height)], fill=(255, 255, 255, 200), width=2
        )
    for k in range(1, rows):
        draw.line(
            [(0, k * ch), (img.width, k * ch)], fill=(255, 255, 255, 200), width=2
        )
    for a in answers:
        r, c = divmod(a, cols)
        box = [c * cw, r * ch, (c + 1) * cw, (r + 1) * ch]
        draw.rectangle(box, fill=(255, 40, 40, 70), outline=(255, 40, 40, 255), width=8)
    Image.alpha_composite(img, overlay).convert("RGB").save(out, "JPEG", quality=80)


def main():
    img_dir = SRC / "static" / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    for old in img_dir.glob("*.jpg"):
        old.unlink()
    ANSWER_RENDERS.mkdir(parents=True, exist_ok=True)
    for old in ANSWER_RENDERS.glob("*.jpg"):
        old.unlink()
    puzzles = []
    for i, (edited_name, original_name, cols, rows, n) in enumerate(PAIRS, 1):
        edited = load(RAW / edited_name)
        out = ANSWER_RENDERS / f"round{i:02d}_{Path(edited_name).stem}.jpg"
        served = edited.copy()
        served.thumbnail((SERVE_LONG_SIDE, SERVE_LONG_SIDE), Image.LANCZOS)
        # Fresh save with no exif/icc: drops GPS, C2PA block and embedded thumbnail.
        buf = io.BytesIO()
        served.save(buf, "JPEG", quality=88, progressive=True, optimize=True)
        name = hashlib.sha256(buf.getvalue()).hexdigest()[:12] + ".jpg"
        (img_dir / name).write_bytes(buf.getvalue())

        if n == "point":
            n = ("point", 1)
        if isinstance(n, tuple) and original_name is None:
            print(f"p{i} ({edited_name}, point): decoy, answer is no click")
            puzzles.append({"src": f"img/{name}", "mode": "point", "masks": None})
            continue
        if isinstance(n, tuple):
            areas = click_areas(
                edited, align(edited, load(ORIGINALS / original_name)), n[1]
            )
            for k, (edit, accept) in enumerate(areas, 1):
                ys, xs = np.nonzero(edit)
                print(
                    f"p{i} ({edited_name}, point) spot {k}: edit {edit.mean():.1%} of frame,"
                    f" accepted {accept.mean():.1%}, centre ({xs.mean() / edit.shape[1]:.2f},"
                    f" {ys.mean() / edit.shape[0]:.2f})"
                )
            render_click_area(served, areas, out)
            puzzles.append(
                {
                    "src": f"img/{name}",
                    "mode": "point",
                    "masks": [
                        ["".join("1" if v else "0" for v in row) for row in accept]
                        for _, accept in areas
                    ],
                }
            )
            continue

        if original_name is None:
            answers = []
            print(f"p{i} ({edited_name}, {cols}x{rows}): decoy, answer is no squares")
        else:
            counts = changed_per_cell(
                edited, align(edited, load(ORIGINALS / original_name)), cols, rows
            )
            if isinstance(n, list):
                answers = sorted(r * cols + c for r, c in n)
            else:
                answers = sorted(int(k) for k in np.argsort(counts.flat)[::-1][:n])
            cells = " ".join(
                f"r{a // cols}c{a % cols}({counts.flat[a]})" for a in answers
            )
            print(f"p{i} ({edited_name}, {cols}x{rows}): answer {cells}")
            print("\n".join("   " + " ".join(f"{v:5d}" for v in row) for row in counts))

        if answers:
            render_answer(served, cols, rows, answers, out)

        puzzles.append(
            {"src": f"img/{name}", "cols": cols, "rows": rows, "answers": answers}
        )

    (SRC / "answers.json").write_text(json.dumps({"puzzles": puzzles}, indent=2) + "\n")


if __name__ == "__main__":
    main()
