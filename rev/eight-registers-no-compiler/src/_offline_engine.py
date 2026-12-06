"""Generator for the Eight Registers, No Compiler handout (EVMC bytecode images)."""

from __future__ import annotations

import hashlib
from pathlib import Path

MOVI, ADD, XOR, OUT, HALT = 0x17, 0x39, 0x52, 0x8A, 0xFF


def _vm_blob(instructions: list[tuple[int, int, int, int]]) -> bytes:
    return b"EVMC" + b"".join(bytes(item) for item in instructions)


def generate_vm(dist: Path, flag: str) -> None:
    hello = [
        (MOVI, 0, ord("H"), 0),
        (OUT, 0, 0, 0),
        (MOVI, 0, ord("I"), 0),
        (OUT, 0, 0, 0),
        (HALT, 0, 0, 0),
    ]
    # This known-behaviour sample demonstrates both ternary operands and byte wrap.
    math = [
        (MOVI, 0, 250, 0),
        (MOVI, 1, 11, 0),
        (ADD, 2, 0, 1),
        (XOR, 3, 2, 1),
        (HALT, 0, 0, 0),
    ]
    courier = []
    for index, value in enumerate(flag.encode("utf-8")):
        # No MOVI byte is printable ASCII. Every OUT depends on both arithmetic
        # opcodes, so recovering only MOVI/OUT cannot reveal the courier text.
        for attempt in range(256):
            seed = hashlib.sha256(
                f"EVMC courier {flag} {index} {attempt}".encode()
            ).digest()
            left, right = 0x80 | (seed[0] & 0x7F), 0x80 | (seed[1] & 0x7F)
            mask = value ^ ((left + right) & 0xFF)
            if mask < 0x20 or mask >= 0x7F:
                break
        else:
            raise ValueError("could not encode a courier byte")
        r0, r1, r2, r3, r4 = ((index * 5 + offset) % 8 for offset in range(5))
        courier.extend([(MOVI, r0, left, 0), (MOVI, r1, right, 0)])
        if index % 2:
            courier.extend(
                [
                    (ADD, r0, r0, r1),
                    (MOVI, r3, mask, 0),
                    (XOR, r4, r0, r3),
                    (OUT, r4, 0, 0),
                ]
            )
        else:
            courier.extend(
                [
                    (ADD, r2, r0, r1),
                    (MOVI, r3, mask, 0),
                    (XOR, r2, r3, r2),
                    (OUT, r2, 0, 0),
                ]
            )
    # A scratched-out final register calculation resembles one more output
    # byte if the bytecode is scanned statically, but no OUT follows it.
    courier.extend(
        [(MOVI, 6, 0xA1, 0), (MOVI, 7, 0xE2, 0), (XOR, 7, 6, 7), (HALT, 0, 0, 0)]
    )
    (dist / "hello.vm").write_bytes(_vm_blob(hello))
    (dist / "math.vm").write_bytes(_vm_blob(math))
    (dist / "courier.vm").write_bytes(_vm_blob(courier))
