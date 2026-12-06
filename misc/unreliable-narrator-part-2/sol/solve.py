"""Recover the Part 2 flag from the collector's edition spine."""

import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

DEFAULT = Path(__file__).resolve().parents[1] / "distrib/unreliable-narrator.epub"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    with ZipFile(path) as book:
        opf = "EPUB/alternate.opf"
        package = ET.fromstring(book.read(opf))
        manifest = {
            item.get("id"): item.get("href")
            for item in package.iterfind("./{*}manifest/{*}item")
        }
        fragments = []
        for itemref in package.iterfind("./{*}spine/{*}itemref"):
            href = manifest[itemref.get("idref")]
            if itemref.get("linear") != "no" or not href.startswith("notes/"):
                continue
            page = book.read(posixpath.join(posixpath.dirname(opf), href)).decode()
            fragment = re.search(r'class="flag-fragment">([A-Z]+)<', page)[1]
            print(f"{itemref.get('idref')}  {href:18}  {fragment}")
            fragments.append(fragment)
    print("CYBLTZ2026{" + "".join(fragments) + "}")


if __name__ == "__main__":
    main()
