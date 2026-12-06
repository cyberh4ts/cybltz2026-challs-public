"""Pull one file out of the remote firmware archive with HTTP range requests.

Usage: python3 solve.py [http://host:22022]
"""

import re
import struct
import sys
import urllib.request
import zlib

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:22022"
URL = BASE + "/pub/firmware/pablo-eldo-firmware-archive-2009-2026.zip"


def fetch(start, end):
    req = urllib.request.Request(URL, headers={"Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 206, resp.status
        return resp.read()


def total_size():
    with urllib.request.urlopen(urllib.request.Request(URL, method="HEAD")) as resp:
        assert resp.headers["Accept-Ranges"] == "bytes"
        return int(resp.headers["Content-Length"])


size = total_size()
print(f"archive is {size} bytes ({size / 2**30:.0f} GiB)")

# 1. The end-of-central-directory record and the ZIP64 locator sit in the last bytes.
tail = fetch(size - 1024, size - 1)
eocd = tail.rfind(b"PK\x05\x06")
cd_size, cd_offset = struct.unpack_from("<II", tail, eocd + 12)
if cd_offset == 0xFFFFFFFF:
    locator = tail.rfind(b"PK\x06\x07")
    (z64_offset,) = struct.unpack_from("<Q", tail, locator + 8)
    z64 = fetch(z64_offset, z64_offset + 55)
    cd_size, cd_offset = struct.unpack_from("<QQ", z64, 40)
print(f"central directory: {cd_size} bytes at offset {cd_offset}")

# 2. Read the central directory and list every entry.
cd = fetch(cd_offset, cd_offset + cd_size - 1)
entries = {}
p = 0
while p < len(cd) and cd[p : p + 4] == b"PK\x01\x02":
    method, _, _, _, csize, usize, nlen, xlen, clen = struct.unpack_from(
        "<HHHIIIHHH", cd, p + 10
    )
    (offset,) = struct.unpack_from("<I", cd, p + 42)
    name = cd[p + 46 : p + 46 + nlen].decode()
    extra = cd[p + 46 + nlen : p + 46 + nlen + xlen]
    q = 0
    while q < len(extra):
        tag, length = struct.unpack_from("<HH", extra, q)
        if tag == 1 and offset == 0xFFFFFFFF:
            (offset,) = struct.unpack_from("<Q", extra, q + 4)
        q += 4 + length
    entries[name] = (method, csize, offset)
    p += 46 + nlen + xlen + clen
print(f"{len(entries)} entries")

interesting = [n for n in entries if not re.search(r"(\.bin|RELEASE_NOTES\.txt)$", n)]
print("not firmware or release notes:", interesting)
target = interesting[0]

# 3. Read the local header to find where the data starts, then fetch and inflate it.
method, csize, offset = entries[target]
header = fetch(offset, offset + 29)
nlen, xlen = struct.unpack_from("<HH", header, 26)
data_start = offset + 30 + nlen + xlen
data = fetch(data_start, data_start + csize - 1)
content = zlib.decompress(data, -15) if method == 8 else data
print(content.decode())

flag = re.search(rb"CYBLTZ2026\{[^}]+\}", content)
print(flag[0].decode() if flag else "flag not found")
