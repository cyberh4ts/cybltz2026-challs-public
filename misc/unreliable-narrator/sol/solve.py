"""Validate the distributed EPUB and solve it without reading authoring files."""

import posixpath
import re
import string
import sys
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from fontTools.ttLib import TTFont


def solve(path):
    with ZipFile(path) as book:
        names = set(book.namelist())
        assert book.testzip() is None, "Corrupt archive"
        first = book.infolist()[0]
        assert first.filename == "mimetype" and first.compress_type == ZIP_STORED
        assert book.read("mimetype") == b"application/epub+zip"
        assert not any(
            n.endswith(".py") or "clear" in n or "base.ttf" in n or "encoded_clue" in n
            for n in names
        ), "Authoring files leaked"
        for name in names:
            if name.endswith((".xml", ".opf", ".xhtml")):
                document = ET.fromstring(book.read(name))
                if name.endswith(".xhtml"):
                    for element in document.iter():
                        href = element.get("href")
                        if href and not href.startswith("#"):
                            target = posixpath.normpath(
                                posixpath.join(
                                    posixpath.dirname(name), href.split("#")[0]
                                )
                            )
                            assert target in names, f"Broken link: {name} -> {href}"
        container = ET.fromstring(book.read("META-INF/container.xml"))
        packages = []
        for rootfile in container.findall(".//{*}rootfile"):
            name = rootfile.attrib["full-path"]
            package = ET.fromstring(book.read(name))
            manifest = {
                e.attrib["id"]: e for e in package.findall("./{*}manifest/{*}item")
            }
            for item in manifest.values():
                assert (
                    posixpath.join(posixpath.dirname(name), item.attrib["href"])
                    in names
                )
            for item in package.findall("./{*}spine/{*}itemref"):
                assert item.attrib["idref"] in manifest, "Unresolved spine entry"
            nav = next(e for e in manifest.values() if e.get("properties") == "nav")
            nav_path = posixpath.join(posixpath.dirname(name), nav.attrib["href"])
            nav_doc = ET.fromstring(book.read(nav_path))
            links = nav_doc.findall(".//{*}a")
            assert links, "Empty navigation"
            for link in links:
                assert (
                    posixpath.normpath(
                        posixpath.join(posixpath.dirname(nav_path), link.attrib["href"])
                    )
                    in names
                )
            packages.append((name, package, manifest))
        name, package, manifest = next(p for p in packages if "collector-note" in p[2])
        directory = posixpath.dirname(name)
        assert "META-INF/encryption.xml" not in names, (
            "Manual path must not require font deobfuscation"
        )
        data = book.read(
            posixpath.join(directory, manifest["narrator-font"].attrib["href"])
        )
        with TTFont(BytesIO(data)) as font:
            cmap = font.getBestCmap()
            # This font retains its original glyph names despite remapping codepoints.
            mapping = {
                chr(code): glyph
                for code, glyph in cmap.items()
                if len(glyph) == 1 and glyph in string.ascii_uppercase
            }
        printer = ET.fromstring(
            book.read(
                posixpath.join(directory, manifest["collector-note"].attrib["href"])
            )
        )
        encoded = next(
            "".join(e.itertext()).strip()
            for e in printer.iter()
            if e.get("class") == "narrator-clue"
        )
        clue = "".join(mapping.get(c, c) for c in encoded)
        assert encoded != clue, "Source text must stay encoded"
        assert re.fullmatch(r"CYBLTZ2026\{[A-Z_]+\}", clue), clue
        css = book.read(
            posixpath.join(directory, manifest["css"].attrib["href"])
        ).decode()
        face = re.search(r"@font-face\s*\{[^}]*\}", css)
        assert (
            face and '"Narrator"' in face[0] and "../fonts/narrator.ttf" in face[0]
        ), "Decoding font must remain discoverable"
        assert "Narrator" not in css.replace(face[0], ""), (
            "Decoding font must not be applied by default"
        )
        assert re.search(r"\.narrator-clue\s*\{[^}]*font-family:\s*serif\s*;", css), (
            "Clue must default to ordinary type"
        )
        assert re.search(r"\.flag-fragment\s*\{[^}]*font-family:\s*serif\s*;", css)
        annotation_paths = {
            e.get("href")
            for e in manifest.values()
            if e.get("href").startswith("notes/")
        }
        assert len(annotation_paths) == 10, "Expected ten annotations"
        all_fragments = {}
        for href in annotation_paths:
            doc = ET.fromstring(book.read(posixpath.join(directory, href)))
            text = next(e.text for e in doc.iter() if e.get("class") == "flag-fragment")
            assert re.fullmatch(r"[A-Z]+", text), (
                "Annotation must contain a readable fragment"
            )
            all_fragments[href] = text
        assert len({len(f) for f in all_fragments.values()}) == 1, (
            "Decoys must match fragment length"
        )
        fragments = []
        selected_paths = []
        for item in package.findall("./{*}spine/{*}itemref"):
            if item.get("linear") != "no":
                continue
            doc = ET.fromstring(
                book.read(
                    posixpath.join(
                        directory, manifest[item.attrib["idref"]].attrib["href"]
                    )
                )
            )
            fragment = next(
                (e.text for e in doc.iter() if e.get("class") == "flag-fragment"), None
            )
            if fragment:
                href = manifest[item.attrib["idref"]].attrib["href"]
                selected_paths.append(href)
                fragments.append(all_fragments[href])
        assert len(fragments) == 6, "Expected six flag fragments"
        assert selected_paths == [
            "notes/note7.xhtml",
            "notes/note2.xhtml",
            "notes/note10.xhtml",
            "notes/note4.xhtml",
            "notes/note1.xhtml",
            "notes/note9.xhtml",
        ]
        body = "".join(fragments)
        colophon = book.read(
            posixpath.join(directory, manifest["colophon"].attrib["href"])
        ).decode()
        assert "CYBLTZ2026{" not in colophon, "Colophon must not supply the flag"
        flag = "CYBLTZ2026{" + body + "}"
        assert re.fullmatch(r"CYBLTZ2026\{[A-Za-z0-9_]+\}", flag), flag
        assert flag != clue, "Challenges need distinct flags"
        for name in names:
            if name.endswith((".xhtml", ".xml", ".opf", ".css", ".txt")):
                for secret in (clue, flag):
                    assert secret.encode() not in book.read(name), (
                        f"Plaintext flag leaked in {name}"
                    )
        return clue, flag


if __name__ == "__main__":
    path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "distrib/unreliable-narrator.epub"
    )
    for part, value in enumerate(solve(path), 1):
        print(f"Part {part}: {value}")
    print("EPUB integrity, references, font clue, and solution: PASS")
