"""Tests for the virtual archive and range parsing.

The archive is only ever a byte layout, so these check the facts the
challenge depends on: Python's zipfile (which remotezip builds on) accepts the
ZIP64 layout and its CRCs, the leaked config holds the flag, and the leak sits
mid-archive where a tail grab cannot reach it.
"""

import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from archive import LEAK_PATH, Archive  # noqa: E402
from server import parse_range  # noqa: E402

FLAG = "CYBLTZ2026{unit_test}"
ARCHIVE = Archive(FLAG)


class RemoteFile(io.RawIOBase):
    def __init__(self, archive):
        self.archive, self.pos = archive, 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, offset, whence=0):
        self.pos = {0: 0, 1: self.pos, 2: self.archive.size}[whence] + offset
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        n = self.archive.size - self.pos if n is None or n < 0 else n
        data = self.archive.read(self.pos, n)
        self.pos += len(data)
        return data


def test_zipfile_reads_leak_and_verifies_crcs():
    with zipfile.ZipFile(RemoteFile(ARCHIVE)) as zf:
        assert len(zf.infolist()) == len(ARCHIVE.members)
        assert f"admin_password={FLAG}".encode() in zf.read(LEAK_PATH)
        firmware = [i for i in zf.infolist() if i.filename.endswith(".bin")]
        for info in (firmware[0], firmware[-1]):
            # read() raises BadZipFile on a CRC mismatch.
            assert len(zf.read(info)) == info.file_size


def test_leak_is_beyond_4gib_and_far_from_the_tail():
    leak = next(m for m in ARCHIVE.members if m.name == LEAK_PATH)
    assert leak.offset > 0xFFFFFFFF
    assert ARCHIVE.size - leak.offset > 50 * 2**30
    assert FLAG.encode() not in ARCHIVE.read(ARCHIVE.size - 64 * 2**20, 64 * 2**20)


def test_parse_range():
    assert parse_range(None, 100) is None
    assert parse_range("bytes=0-9", 100) == (0, 9)
    assert parse_range("bytes=90-", 100) == (90, 99)
    assert parse_range("bytes=-10", 100) == (90, 99)
    assert parse_range("bytes=-500", 100) == (0, 99)
    assert parse_range("bytes=95-500", 100) == (95, 99)
    assert parse_range("bytes=100-", 100) == "unsatisfiable"
    assert parse_range("bytes=-0", 100) == "unsatisfiable"
    assert parse_range("bytes=0-1,5-6", 100) is None
    assert parse_range("bytes=5-3", 100) is None
