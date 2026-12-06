"""Generate and verify the Packet Kueh handout."""

from __future__ import annotations

import base64
import struct
import zlib
from pathlib import Path


def _chunks(data: bytes, count: int) -> list[bytes]:
    size, extra = divmod(len(data), count)
    out = []
    offset = 0
    for index in range(count):
        take = size + (1 if index < extra else 0)
        out.append(data[offset : offset + take])
        offset += take
    return out


def _checksum16(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    value = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while value >> 16:
        value = (value & 0xFFFF) + (value >> 16)
    return (~value) & 0xFFFF


def _ipv4_packet(
    payload: bytes,
    *,
    source: bytes = b"\x0a\x1a\x03\x2c",
    destination: bytes = b"\x0a\x1a\x03\x50",
    ident: int = 0x2602,
    fragment_offset: int = 0,
    more_fragments: bool = False,
    protocol: int = 17,
) -> bytes:
    flags_offset = (0x2000 if more_fragments else 0) | (fragment_offset // 8)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        20 + len(payload),
        ident,
        flags_offset,
        64,
        protocol,
        0,
        source,
        destination,
    )
    header = header[:10] + struct.pack("!H", _checksum16(header)) + header[12:]
    ethernet = b"\x02\x00\x00\x00\x00\x50\x02\x00\x00\x00\x00\x2c\x08\x00"
    return ethernet + header + payload


def _udp_datagram(payload: bytes, source_port: int, destination_port: int) -> bytes:
    return (
        struct.pack("!HHHH", source_port, destination_port, len(payload) + 8, 0)
        + payload
    )


def _write_pcap(path: Path, frames: list[tuple[int, int, bytes]]) -> None:
    with path.open("wb") as handle:
        handle.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for seconds, micros, frame in frames:
            handle.write(struct.pack("<IIII", seconds, micros, len(frame), len(frame)))
            handle.write(frame)


def _read_pcap(path: Path) -> list[bytes]:
    blob = path.read_bytes()
    if len(blob) < 24 or blob[:4] != struct.pack("<I", 0xA1B2C3D4):
        raise ValueError("unsupported PCAP")
    frames = []
    offset = 24
    while offset + 16 <= len(blob):
        _, _, included, _ = struct.unpack_from("<IIII", blob, offset)
        offset += 16
        frames.append(blob[offset : offset + included])
        offset += included
    return frames


def _ipv4_fields(frame: bytes) -> tuple[int, int, bool, int, bytes]:
    if len(frame) < 34 or frame[12:14] != b"\x08\x00":
        raise ValueError("not IPv4")
    ip = frame[14:]
    ihl = (ip[0] & 0x0F) * 4
    ident = struct.unpack_from("!H", ip, 4)[0]
    flags_offset = struct.unpack_from("!H", ip, 6)[0]
    fragment_offset = (flags_offset & 0x1FFF) * 8
    more = bool(flags_offset & 0x2000)
    protocol = ip[9]
    total = struct.unpack_from("!H", ip, 2)[0]
    return ident, fragment_offset, more, protocol, ip[ihl:total]


def generate_packet_kueh(dist: Path, flag: str) -> None:
    encoded = base64.b64encode(flag.encode())
    pieces = _chunks(encoded, 7)
    if base64.b64decode(b"".join(pieces), validate=True).decode() != flag:
        raise ValueError("Packet Kueh Base64 fragmentation did not round-trip")

    chain = [0, 4, 1, 6, 2, 5, 3]
    genuine: dict[int, bytes] = {}
    for position, record_id in enumerate(chain):
        nxt = chain[position + 1] if position + 1 < len(chain) else 255
        prefix = b"PKUEH|%d|%d|" % (record_id, nxt) + pieces[position]
        genuine[record_id] = prefix + b"|%08x" % (zlib.crc32(prefix) & 0xFFFFFFFF)

    # Look-alikes reuse the genuine IDs and links with corrupted CRCs, so every
    # ID 0-6 appears twice and only the checksum tells the copies apart.
    decoy_text = (b"cold-kueh-wrong-steamer-" * (len(flag) // 24 + 1))[: len(flag)]
    decoy_pieces = _chunks(base64.b64encode(decoy_text), 7)
    decoys: dict[int, bytes] = {}
    for position, record_id in enumerate(chain):
        nxt = chain[position + 1] if position + 1 < len(chain) else 255
        prefix = b"PKUEH|%d|%d|" % (record_id, nxt) + decoy_pieces[position]
        invalid_crc = (zlib.crc32(prefix) ^ 1) & 0xFFFFFFFF
        decoys[record_id] = prefix + b"|%08x" % invalid_crc

    frames = []
    genuine_capture_order = [6, 0, 3, 1, 5, 4, 2]
    # Mixed order: neither first-seen nor last-seen per ID is always genuine.
    decoy_capture_order = [2, 5, 0, 4, 3, 1, 6]
    for capture_index, (record_id, decoy_id) in enumerate(
        zip(genuine_capture_order, decoy_capture_order)
    ):
        udp = _udp_datagram(genuine[record_id], 41000 + record_id, 6262)
        frames.append(
            (
                1_782_902_400 + capture_index,
                11000 + record_id,
                _ipv4_packet(udp, ident=0x4100 + record_id),
            )
        )
        decoy_udp = _udp_datagram(decoys[decoy_id], 41000 + decoy_id, 6262)
        frames.append(
            (
                1_782_902_400 + capture_index,
                13000 + decoy_id,
                _ipv4_packet(decoy_udp, ident=0x4100 + decoy_id),
            )
        )
        noise = _udp_datagram(b"delivery-status=warming", 53000, 5353)
        frames.append(
            (
                1_782_902_400 + capture_index,
                15000 + record_id,
                _ipv4_packet(noise, ident=0x5100 + record_id),
            )
        )
    # This wrapper is intact but belongs to a one-record training order. A
    # checksum alone is not enough; the courier's ID-0 chain must reach seven.
    training_prefix = b"PKUEH|20|255|" + base64.b64encode(b"training-order")
    training = training_prefix + b"|%08x" % (zlib.crc32(training_prefix) & 0xFFFFFFFF)
    frames.append(
        (
            1_782_902_410,
            22000,
            _ipv4_packet(_udp_datagram(training, 41020, 6262), ident=0x4120),
        )
    )
    _write_pcap(dist / "packet_kueh.pcap", frames)


def solve_packet_kueh(dist: Path) -> str:
    records: dict[int, tuple[int, bytes]] = {}
    for frame in _read_pcap(dist / "packet_kueh.pcap"):
        try:
            _, _, _, protocol, payload = _ipv4_fields(frame)
        except ValueError:
            continue
        if protocol != 17 or len(payload) < 8:
            continue
        body = payload[8:]
        if not body.startswith(b"PKUEH|"):
            continue
        prefix, checksum = body.rsplit(b"|", 1)
        if f"{zlib.crc32(prefix) & 0xFFFFFFFF:08x}".encode() != checksum:
            continue
        _, record_id, nxt, piece = prefix.split(b"|", 3)
        records[int(record_id)] = (int(nxt), piece)

    pieces = []
    record_id = 0
    visited = set()
    while record_id != 255:
        if record_id in visited:
            raise ValueError("Packet Kueh next chain contains a loop")
        if record_id not in records:
            raise ValueError(
                f"Packet Kueh record {record_id} is missing or checksum-invalid"
            )
        visited.add(record_id)
        record_id, piece = records[record_id]
        pieces.append(piece)
    if len(visited) != 7:
        raise ValueError(
            "Packet Kueh chain did not contain exactly seven genuine records"
        )
    return base64.b64decode(b"".join(pieces), validate=True).decode()
