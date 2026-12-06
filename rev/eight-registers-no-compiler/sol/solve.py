"""Run an EVMC bytecode image and print what it outputs.

The instruction set is recovered from the two sample images: every
instruction is four bytes (opcode, a, b, c) following the four-byte EVMC
magic, and there are eight byte-sized registers that start at zero.
"""

import argparse
from pathlib import Path

DEFAULT_IMAGE = Path(__file__).resolve().parents[1] / "distrib" / "courier.vm"

MOVI = 0x17  # reg[a] = b
ADD = 0x39  # reg[a] = (reg[b] + reg[c]) mod 256
XOR = 0x52  # reg[a] = reg[b] ^ reg[c]
OUT = 0x8A  # emit reg[a]
HALT = 0xFF


def run(image: Path) -> tuple[bytes, list[int]]:
    data = image.read_bytes()
    if data[:4] != b"EVMC" or (len(data) - 4) % 4:
        raise ValueError("not an EVMC image")
    reg = [0] * 8
    out = bytearray()
    for pc in range(4, len(data), 4):
        op, a, b, c = data[pc : pc + 4]
        if op == MOVI:
            reg[a] = b
        elif op == ADD:
            reg[a] = (reg[b] + reg[c]) & 0xFF
        elif op == XOR:
            reg[a] = reg[b] ^ reg[c]
        elif op == OUT:
            out.append(reg[a])
        elif op == HALT:
            break
        else:
            raise ValueError(f"unknown opcode {op:#04x} at offset {pc:#x}")
    return bytes(out), reg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image", nargs="?", type=Path, default=DEFAULT_IMAGE)
    parser.add_argument(
        "--registers", action="store_true", help="also print the final registers"
    )
    args = parser.parse_args()
    output, registers = run(args.image)
    print(output.decode("latin-1"))
    if args.registers:
        print(" ".join(f"r{index}={value}" for index, value in enumerate(registers)))


if __name__ == "__main__":
    main()
