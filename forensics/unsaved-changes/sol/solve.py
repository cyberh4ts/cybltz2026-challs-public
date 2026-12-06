"""Replay the unsaved edits in a Windows 11 Notepad TabState file.

Usage: python solve.py <TabState folder or .bin file>...

For every tab file it prints the saved content, then each version of the text as the
unsaved buffer chunks are applied in order, and finally the longest version seen,
which is where text that was later deleted shows up.

Format: https://github.com/ogmini/Notepad-State-Library (Tabstate section).
"""

import sys
import zlib
from pathlib import Path


class Reader:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos

    def byte(self) -> int:
        return self.take(1)[0]

    def take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise EOFError
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def uleb(self) -> int:
        value = shift = 0
        while True:
            b = self.byte()
            value |= (b & 0x7F) << shift
            shift += 7
            if b < 0x80:
                return value

    def utf16(self, chars: int) -> str:
        return self.take(chars * 2).decode("utf-16-le")

    def crc(self, start: int) -> None:
        stored = self.take(4)
        if stored != zlib.crc32(self.data[start : self.pos - 4]).to_bytes(4, "big"):
            raise ValueError(f"CRC mismatch for bytes {start:#x}-{self.pos - 4:#x}")


def parse(data: bytes) -> tuple[str, str, list[tuple[int, int, str]]]:
    """Return (kind, saved content, chunks) for a tab file."""
    if data[:2] != b"NP":
        raise ValueError("not a Notepad state file")
    r = Reader(data, 2)
    r.uleb()  # sequence number
    crc_start = r.pos
    type_flag = r.uleb()
    if type_flag == 0:
        kind = "unsaved tab"
        r.byte()  # always 1
    elif type_flag == 1:
        path = r.utf16(r.uleb())
        kind = f"file tab ({path})"
        r.uleb()  # saved file content length
        r.take(2)  # encoding, line endings
        r.uleb()  # timestamp
        r.take(32 + 2)  # SHA-256 of the saved file, unknown
    else:
        raise ValueError(f"state file (type {type_flag}), no text")
    r.uleb()  # selection start
    r.uleb()  # selection end
    r.take(3)  # word wrap, right to left, show unicode
    r.take(r.uleb())  # more options
    content = r.utf16(r.uleb())
    r.byte()  # unsaved flag
    r.crc(crc_start)

    chunks = []
    while r.pos < len(data):
        start = r.pos
        try:
            position, deleted, added = r.uleb(), r.uleb(), r.uleb()
            text = r.utf16(added)
            r.crc(start)
        except (EOFError, ValueError):
            break  # a chunk still being written when the file was copied
        chunks.append((position, deleted, text))
    return kind, content, chunks


def replay(content: str, chunks: list[tuple[int, int, str]]) -> list[str]:
    versions = [content]
    for position, deleted, text in chunks:
        content = content[:position] + text + content[position + deleted :]
        versions.append(content)
    return versions


def show(text: str) -> str:
    return repr(text.replace("\r", "\n"))


def main() -> None:
    files = []
    for arg in sys.argv[1:] or ["."]:
        p = Path(arg)
        files += sorted(p.glob("*.bin")) if p.is_dir() else [p]
    for f in files:
        try:
            kind, content, chunks = parse(f.read_bytes())
        except ValueError as e:
            print(f"{f.name}: skipped, {e}")
            continue
        print(
            f"{f.name}: {kind}, saved content {show(content)}, {len(chunks)} unsaved chunks"
        )
        versions = replay(content, chunks)
        for i, ((position, deleted, text), version) in enumerate(
            zip(chunks, versions[1:]), 1
        ):
            print(f"  {i:3} at {position:3} -{deleted} +{text!r:8} -> {show(version)}")
        if chunks:
            print(f"  longest version: {show(max(versions, key=len))}")
            print(f"  as it looks now: {show(versions[-1])}")


if __name__ == "__main__":
    main()
