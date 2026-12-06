# /// script
# dependencies = ["pillow"]
# ///
"""Rasterise the flag into horizontal bars and write them to bars.txt (x y length,
one bar per line, y up). bars.txt is a build input only: Builder.cs re-encodes it
through Unity's transform hierarchy into Assets/Resources/flag.bytes, and neither
the flag string nor these plain coordinates ship in the game.

    uv run gen_flag.py            # regenerate bars.txt
    uv run gen_flag.py --preview  # also print the bitmap
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FLAG = "CYBLTZ2026{w4sd_c4nt_s4v3_y4_h3r3}"
FONT = "/usr/share/fonts/ttf-ia-writer/iAWriterDuospace-Bold.ttf"
SIZE = 18


def main() -> None:
    font = ImageFont.truetype(FONT, SIZE)
    img = Image.new("1", (int(font.getlength(FLAG)) + 4, SIZE * 2), 0)
    d = ImageDraw.Draw(img)
    d.fontmode = "1"  # no antialiasing
    d.text((2, 2), FLAG, fill=1, font=font)
    img = img.crop(img.getbbox())
    px = img.load()

    bars = []
    for y in range(img.height):
        x = 0
        while x < img.width:
            if px[x, y]:
                start = x
                while x < img.width and px[x, y]:
                    x += 1
                bars.append((start, img.height - 1 - y, x - start))
            else:
                x += 1

    if "--preview" in sys.argv:
        for y in range(img.height):
            print("".join("#" if px[x, y] else " " for x in range(img.width)))
    out = Path(__file__).parent / "bars.txt"
    out.write_text("".join(f"{x} {y} {n}\n" for x, y, n in bars))
    print(f"{len(bars)} bars, {img.width}x{img.height} -> {out}")


if __name__ == "__main__":
    main()
