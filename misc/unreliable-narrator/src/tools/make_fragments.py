"""Generate equally sized readable note fragments, including decoys."""

import random
import re
import string
import xml.etree.ElementTree as ET
from pathlib import Path

from puzzle import PART2_FLAG

ROOT = Path(__file__).resolve().parents[2]


def generate():
    match = re.fullmatch(r"CYBLTZ2026\{([A-Z]+)\}", PART2_FLAG)
    if not match:
        raise ValueError("Part 2 body must use uppercase ASCII letters")
    package = ET.parse(ROOT / "src/EPUB/alternate.opf")
    manifest = {
        e.get("id"): e.get("href") for e in package.findall("./{*}manifest/{*}item")
    }
    selected = [
        manifest[e.get("idref")]
        for e in package.findall("./{*}spine/{*}itemref")
        if e.get("linear") == "no" and manifest[e.get("idref")].startswith("notes/")
    ]
    body = match[1]
    if len(selected) != 6 or len(body) < 24 or len(body) % 6:
        raise ValueError(
            "Expected six notes and a body of at least 24 letters, divisible by six"
        )
    width = len(body) // 6
    fragments = {
        name: body[i * width : (i + 1) * width] for i, name in enumerate(selected)
    }
    rng = random.Random(2026)
    for name in sorted(n for n in manifest.values() if n.startswith("notes/")):
        if name not in fragments:
            fragment = "".join(rng.choices(string.ascii_uppercase, k=width))
            while fragment in fragments.values():
                fragment = "".join(rng.choices(string.ascii_uppercase, k=width))
            fragments[name] = fragment
        path = ROOT / "src/EPUB" / name
        text, count = re.subn(
            r'(<code class="flag-fragment">).*?(</code>)',
            lambda m: m[1] + fragments[name] + m[2],
            path.read_text(encoding="utf-8"),
        )
        if count != 1:
            raise ValueError(f"Expected one fragment in {name}")
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    generate()
