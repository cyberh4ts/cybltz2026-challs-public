"""Generate the decoding font and the first challenge's encoded flag."""

import re
from pathlib import Path

from fontTools.ttLib import TTFont
from puzzle import PART1_FLAG, PLAIN_TO_CIPHER, encode

ROOT = Path(__file__).resolve().parents[2]


def generate():
    if not re.fullmatch(r"CYBLTZ2026\{[A-Z_]+\}", PART1_FLAG):
        raise ValueError("Part 1 body must use uppercase ASCII letters and underscores")
    with TTFont(ROOT / "src/fonts/base.ttf") as font:
        original = font.getBestCmap().copy()
        for table in font["cmap"].tables:
            if table.isUnicode():
                for plain, cipher in PLAIN_TO_CIPHER.items():
                    table.cmap[ord(cipher)] = original[ord(plain)]
        font.save(ROOT / "src/EPUB/fonts/narrator.ttf")
    encoded = encode(PART1_FLAG)
    path = ROOT / "src/EPUB/text/printer.xhtml"
    text, count = re.subn(
        r'(<p class="narrator-clue">).*?(</p>)',
        lambda m: m[1] + "\n    " + encoded + "\n" + m[2],
        path.read_text(encoding="utf-8"),
        flags=re.DOTALL,
    )
    if count != 1:
        raise ValueError("Expected one printer flag slot")
    path.write_text(text, encoding="utf-8")
    (ROOT / "src/encoded_clue.txt").write_text(encoded, encoding="utf-8")


if __name__ == "__main__":
    generate()
