"""Regenerate the puzzle and package only publication resources."""

import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"


def build():
    for tool in ("make_font.py", "make_fragments.py"):
        subprocess.run([sys.executable, str(SOURCE / "tools" / tool)], check=True)
    files = {"META-INF/container.xml"}
    container = ET.parse(SOURCE / "META-INF/container.xml")
    for rootfile in container.findall(".//{*}rootfile"):
        package_path = Path(rootfile.attrib["full-path"])
        files.add(package_path.as_posix())
        package = ET.parse(SOURCE / package_path)
        for item in package.findall(".//{*}manifest/{*}item"):
            files.add((package_path.parent / item.attrib["href"]).as_posix())
    output = ROOT / "distrib/unreliable-narrator.epub"
    output.parent.mkdir(exist_ok=True)
    temporary = output.with_suffix(".tmp")
    try:
        with ZipFile(temporary, "w") as epub:
            epub.writestr("mimetype", b"application/epub+zip", compress_type=ZIP_STORED)
            for name in sorted(files):
                epub.write(SOURCE / name, name, compress_type=ZIP_DEFLATED)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Created: {output}")


if __name__ == "__main__":
    build()
