"""A ~240 GiB ZIP64 firmware archive that exists only as a byte layout.

Nothing is written to disk. The archive is a list of segments (headers,
compressed release notes, the leaked config, and "firmware images" whose bytes
are a repeating pseudo-random block), and `read()` assembles any byte range on
demand. Every CRC and offset is real, so standard zip tools accept it.
"""

import bisect
import random
import struct
import zlib
from dataclasses import dataclass

BLOCK_SIZE = 1 << 20
LEAK_YEAR, LEAK_MODEL, LEAK_VERSION = 2017, "PE-3200", "3.1.0"
LEAK_PATH = f"{LEAK_YEAR}/{LEAK_MODEL}/{LEAK_VERSION}/provisioning/factory.cfg"

MODELS = [
    "PE-1000",
    "PE-1200",
    "PE-1500",
    "PE-2100",
    "PE-2400",
    "PE-3200",
    "PE-3600",
    "PE-4000",
    "PE-5100",
    "PE-5400",
    "PE-6000",
    "PE-7200",
    "PX-AX3",
    "PX-AX6",
    "PX-BE9",
]
CHANGES = [
    "Fixed WAN reconnect after PPPoE timeout",
    "Updated root certificate bundle",
    "Improved 5 GHz channel selection",
    "Patched DNS rebinding protection bypass",
    "Fixed web UI session expiry on Safari",
    "Added IPv6 prefix delegation support",
    "Reduced boot time by 4 seconds",
    "Fixed LED behaviour during firmware upgrade",
    "Updated OpenSSL",
    "Fixed guest network isolation regression",
    "Improved mesh backhaul stability",
    "Fixed UPnP port mapping leak",
]


def _dos_datetime(year, month, day):
    return ((year - 1980) << 9 | month << 5 | day, 12 << 11)


def _deflated_member(name, content, date):
    return Member(
        name,
        8,
        zlib.crc32(content),
        len(content),
        zlib.compress(content, 9, wbits=-15),
        date,
    )


def _leak_contents(flag):
    return (
        "[defaults]\n"
        "country=SG\n"
        "ssid_prefix=PabloEldo-\n"
        "wifi_key_scheme=serial_sha1_trunc12\n"
        "telnet_enabled=0\n"
        "\n"
        "[support]\n"
        "admin_user=pe_support\n"
        f"admin_password={flag}\n"
        "remote_mgmt_port=8443\n"
    ).encode()


@dataclass
class Member:
    name: str
    method: int  # 0 = stored, 8 = deflate
    crc: int
    size: int
    data: bytes | None  # compressed bytes; None means firmware filler
    date: tuple
    offset: int = 0


def _build_members(flag, seed):
    rng = random.Random(seed)
    members = []
    for year in range(2009, 2027):
        for model in MODELS:
            leak_dir = (year, model) == (LEAK_YEAR, LEAK_MODEL)
            versions = {LEAK_VERSION} if leak_dir else set()
            if not leak_dir and rng.random() < 0.3:
                continue
            while len(versions) < 18:
                versions.add(
                    f"{rng.randint(1, 4)}.{rng.randint(0, 9)}.{rng.randint(0, 30)}"
                )
            for version in sorted(
                versions, key=lambda v: tuple(map(int, v.split(".")))
            ):
                base = f"{year}/{model}/{version}"
                date = _dos_datetime(year, rng.randint(1, 12), rng.randint(1, 28))
                size = rng.randint(36, 104) * BLOCK_SIZE + rng.randrange(
                    0, BLOCK_SIZE, 512
                )
                fw_name = f"{model.replace('-', '')}_{version.replace('.', '_')}.bin"
                members.append(Member(f"{base}/{fw_name}", 0, 0, size, None, date))
                notes = (
                    f"{model} firmware {version}\n\n"
                    + "".join(
                        f"- {c}\n" for c in rng.sample(CHANGES, rng.randint(2, 5))
                    )
                ).encode()
                members.append(
                    _deflated_member(f"{base}/RELEASE_NOTES.txt", notes, date)
                )
                if leak_dir and version == LEAK_VERSION:
                    leak_date = _dos_datetime(LEAK_YEAR, 4, 3)
                    members.append(
                        _deflated_member(LEAK_PATH, _leak_contents(flag), leak_date)
                    )
    return members


class Archive:
    def __init__(self, flag, seed=2017):
        self.block = random.Random(seed).randbytes(BLOCK_SIZE)
        self._block_twice = self.block * 2
        self.members = _build_members(flag, seed)
        self._fill_filler_crcs()
        self._layout()

    def _fill_filler_crcs(self):
        # Filler member i holds the first `size` bytes of the endlessly repeated
        # block, so one pass over the longest member yields every member's CRC.
        wanted = sorted({m.size for m in self.members if m.data is None})
        crc_at, crc, done = {}, 0, 0
        for size in wanted:
            while done + BLOCK_SIZE <= size:
                crc = zlib.crc32(self.block, crc)
                done += BLOCK_SIZE
            crc_at[size] = zlib.crc32(self.block[: size - done], crc)
        for m in self.members:
            if m.data is None:
                m.crc = crc_at[m.size]

    def _layout(self):
        self._starts, self._segments = [], []
        pos = 0

        def add(length, payload):
            nonlocal pos
            self._starts.append(pos)
            self._segments.append((length, payload))
            pos += length

        central = []
        for m in self.members:
            m.offset = pos
            name = m.name.encode()
            csize = m.size if m.data is None else len(m.data)
            dosdate, dostime = m.date
            add(
                30 + len(name),
                struct.pack(
                    "<IHHHHHIIIHH",
                    0x04034B50,
                    20,
                    0,
                    m.method,
                    dostime,
                    dosdate,
                    m.crc,
                    csize,
                    m.size,
                    len(name),
                    0,
                )
                + name,
            )
            add(csize, m.data)
            zip64 = m.offset >= 0xFFFFFFFF
            extra = struct.pack("<HHQ", 1, 8, m.offset) if zip64 else b""
            central.append(
                struct.pack(
                    "<IHHHHHHIIIHHHHHII",
                    0x02014B50,
                    0x031E,
                    45 if zip64 else 20,
                    0,
                    m.method,
                    dostime,
                    dosdate,
                    m.crc,
                    csize,
                    m.size,
                    len(name),
                    len(extra),
                    0,
                    0,
                    0,
                    0o100644 << 16,
                    0xFFFFFFFF if zip64 else m.offset,
                )
                + name
                + extra
            )

        cd = b"".join(central)
        cd_offset = pos
        count = len(self.members)
        zip64_eocd = struct.pack(
            "<IQHHIIQQQQ",
            0x06064B50,
            44,
            0x031E,
            45,
            0,
            0,
            count,
            count,
            len(cd),
            cd_offset,
        )
        locator = struct.pack("<IIQI", 0x07064B50, 0, cd_offset + len(cd), 1)
        eocd = struct.pack(
            "<IHHHHIIH",
            0x06054B50,
            0,
            0,
            min(count, 0xFFFF),
            min(count, 0xFFFF),
            len(cd),
            0xFFFFFFFF,
            0,
        )
        tail = cd + zip64_eocd + locator + eocd
        add(len(tail), tail)
        self.size = pos

    def read(self, start, length):
        """Return `length` bytes from `start`, clipped to the end of the archive."""
        out = []
        i = bisect.bisect_right(self._starts, start) - 1
        while length > 0 and i < len(self._segments):
            seg_len, payload = self._segments[i]
            rel = start - self._starts[i]
            take = min(length, seg_len - rel)
            if payload is not None:
                out.append(payload[rel : rel + take])
            else:
                b = rel % BLOCK_SIZE
                if take <= BLOCK_SIZE:
                    out.append(self._block_twice[b : b + take])
                else:
                    out.append(
                        (self.block * ((b + take) // BLOCK_SIZE + 1))[b : b + take]
                    )
            start += take
            length -= take
            i += 1
        return b"".join(out)
