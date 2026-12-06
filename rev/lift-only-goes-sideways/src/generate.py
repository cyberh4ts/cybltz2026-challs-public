from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import zlib


ROOT = Path(__file__).resolve().parents[1]
MASKS = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80)
DECOY_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_{}!?-"
PATH_TRANSITIONS = 34
TOTAL_TRANSITIONS = 132


def seeded_rng(flag: str) -> random.Random:
    seed = hashlib.sha256(b"afterlight-lift-v2\0" + flag.encode("ascii")).digest()
    return random.Random(int.from_bytes(seed, "big"))


def build_state_machine(
    flag: str,
) -> tuple[list[tuple[int, int, int, int]], list[tuple[int, int]], dict[int, str]]:
    if len(flag) != PATH_TRANSITIONS:
        raise ValueError(
            f"production flag must be exactly {PATH_TRANSITIONS} ASCII characters"
        )
    flag.encode("ascii")

    rng = seeded_rng(flag)
    states = [0, *rng.sample(range(1, 256), 49)]
    path_states = [0, *rng.sample(states[1:], PATH_TRANSITIONS)]
    path_set = set(path_states)
    decoy_states = [state for state in states if state not in path_set]

    labels = rng.sample(range(1, 256), TOTAL_TRANSITIONS)
    label_iter = iter(labels)
    records: list[tuple[int, int, int, int]] = []
    accepted_path: list[tuple[int, int]] = []
    card: dict[int, str] = {}

    for old_state, new_state, character in zip(path_states, path_states[1:], flag):
        outgoing_masks = rng.sample(MASKS, 3)
        correct_mask = outgoing_masks[0]
        correct_label = next(label_iter)
        records.append((old_state, new_state, correct_mask, correct_label))
        accepted_path.append((correct_mask, new_state))
        card[correct_label] = character

        for decoy_mask in outgoing_masks[1:]:
            decoy_label = next(label_iter)
            records.append((old_state, rng.choice(states), decoy_mask, decoy_label))
            card[decoy_label] = rng.choice(DECOY_ALPHABET)

    for old_state in decoy_states:
        for decoy_mask in rng.sample(MASKS, 2):
            decoy_label = next(label_iter)
            records.append((old_state, rng.choice(states), decoy_mask, decoy_label))
            card[decoy_label] = rng.choice(DECOY_ALPHABET)

    if len(records) != TOTAL_TRANSITIONS:
        raise AssertionError((len(records), TOTAL_TRANSITIONS))
    if len({(old, mask) for old, _, mask, _ in records}) != len(records):
        raise AssertionError("duplicate deterministic FSM key")

    rng.shuffle(records)
    return records, accepted_path, card


def compiler_paths() -> tuple[Path, Path]:
    clang = shutil.which("clang")
    linker = shutil.which("lld-link")
    if clang and linker:
        return Path(clang), Path(linker)

    llvm_bin = Path(os.environ.get("LLVM_BIN", r"C:\Program Files\LLVM\bin"))
    clang_path = llvm_bin / "clang.exe"
    linker_path = llvm_bin / "lld-link.exe"
    if clang_path.is_file() and linker_path.is_file():
        return clang_path, linker_path
    raise RuntimeError(
        "LLVM clang and lld-link are required; install LLVM or set LLVM_BIN"
    )


def c_array(values: bytes) -> str:
    rows = []
    for offset in range(0, len(values), 16):
        rows.append(
            "    "
            + ", ".join(f"0x{value:02x}" for value in values[offset : offset + 16])
        )
    return ",\n".join(rows)


def firmware_source(blob: bytes) -> str:
    return f"""typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#pragma section(\".lift\", read)
__declspec(allocate(\".lift\")) volatile const u8 state_blob[] = {{
{c_array(blob)}
}};

volatile u8 observed_frame[8];
/* Static storage: the controller state starts at zero and survives frames. */
volatile u8 controller_state;
volatile u8 observed_label;
volatile int observed_count;

__declspec(noinline) u32 table_crc32(const u8 *data, u32 length) {{
    u32 crc = 0xffffffffu;
    for (u32 i = 0; i < length; ++i) {{
        crc ^= data[i];
        for (u32 bit = 0; bit < 8; ++bit) {{
            u32 mask = 0u - (crc & 1u);
            crc = (crc >> 1) ^ (0xedb88320u & mask);
        }}
    }}
    return crc ^ 0xffffffffu;
}}

__declspec(noinline) int decode_state_table(u8 *decoded, u32 capacity) {{
    const volatile u8 *blob = state_blob;
    u16 count = (u16)blob[7] | ((u16)blob[8] << 8);
    u32 table_size = (u32)count * 4u;
    if (table_size > capacity) return -1;
    for (u32 i = 0; i < table_size; ++i) decoded[i] = blob[9 + i] ^ 0xa5u;
    const volatile u8 *stored = blob + 9 + table_size;
    u32 expected = (u32)stored[0] | ((u32)stored[1] << 8) |
                   ((u32)stored[2] << 16) | ((u32)stored[3] << 24);
    if (table_crc32(decoded, table_size) != expected) return -2;
    return (int)count;
}}

__declspec(noinline) int apply_can_frame(u8 state, u16 arbitration_id,
                                         const volatile u8 *frame,
                                         const u8 *records, u16 count,
                                         u8 *next_state, u8 *output_label) {{
    if (arbitration_id != 0x321u) return 0;
    u8 button_mask = frame[0];
    for (u16 i = 0; i < count; ++i) {{
        const u8 *record = records + ((u32)i * 4u);
        if (record[0] == state && record[2] == button_mask) {{
            *next_state = record[1];
            *output_label = record[3];
            return 1;
        }}
    }}
    return 0;
}}

void firmware_entry(void) {{
    u8 decoded[{TOTAL_TRANSITIONS * 4}];
    u8 next_state = 0;
    u8 label = 0;
    int count = decode_state_table(decoded, sizeof(decoded));
    if (count > 0 && apply_can_frame(controller_state, 0x321u, observed_frame, decoded,
                                     (u16)count, &next_state, &label)) {{
        controller_state = next_state;
        observed_label = label;
    }}
    observed_count = count;
}}
"""


def compile_firmware(blob: bytes, destination: Path) -> None:
    clang, linker = compiler_paths()
    with tempfile.TemporaryDirectory(prefix="afterlight_lift_") as temp_dir:
        temp = Path(temp_dir)
        source = temp / "controller.c"
        obj = temp / "controller.obj"
        source.write_text(firmware_source(blob), encoding="ascii")
        subprocess.run(
            [
                str(clang),
                "--target=x86_64-pc-windows-msvc",
                "-O1",
                "-ffreestanding",
                "-fno-builtin",
                "-fno-stack-protector",
                "-c",
                str(source),
                "-o",
                str(obj),
            ],
            check=True,
        )
        subprocess.run(
            [
                str(linker),
                str(obj),
                "/entry:firmware_entry",
                "/subsystem:console",
                "/nodefaultlib",
                "/fixed",
                "/dynamicbase:no",
                "/nxcompat",
                "/machine:x64",
                "/brepro",
                f"/out:{destination}",
            ],
            check=True,
        )


def write_can_log(
    path: Path,
    accepted_path: list[tuple[int, int]],
    records: list[tuple[int, int, int, int]],
    rng: random.Random,
) -> None:
    outgoing: dict[int, set[int]] = {}
    for old_state, _, mask, _ in records:
        outgoing.setdefault(old_state, set()).add(mask)

    lines = ["timestamp can_id_hex data"]
    state = 0
    timestamp = 0.0
    for index, (correct_mask, next_state) in enumerate(accepted_path):
        if index % 2 == 0:
            unmatched = rng.choice(
                [mask for mask in MASKS if mask not in outgoing[state]]
            )
            lines.append(f"{timestamp:08.3f} 321 {unmatched:02x}00000000000000")
            timestamp += 0.007
        if index % 3 == 1:
            lines.append(
                f"{timestamp:08.3f} {rng.choice((0x18F, 0x301, 0x5A0)):03x} {rng.randrange(256):02x}00000000000000"
            )
            timestamp += 0.006

        lines.append(f"{timestamp:08.3f} 321 {correct_mask:02x}00000000000000")
        timestamp += 0.006
        state = next_state

        if index % 6 == 5 or index == len(accepted_path) - 1:
            lines.append(f"{timestamp:08.3f} 322 {state:02x}00000000000000")
            timestamp += 0.009
        timestamp += 0.019

    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def write_cards(
    dist: Path,
    table: bytes,
    card: dict[int, str],
    rng: random.Random,
) -> None:
    card_items = list(card.items())
    rng.shuffle(card_items)
    current_crc = zlib.crc32(table) & 0xFFFFFFFF
    card_lines = [
        "maintenance output card",
        f"# Controller table: LIFTST8 / CRC32={current_crc:08x}",
        "# Opaque label = display character; line order has no meaning",
    ]
    card_lines.extend(f"{label:02x}={character}" for label, character in card_items)
    (dist / "maintenance_card.txt").write_text(
        "\n".join(card_lines) + "\n", encoding="ascii"
    )


def generate(dist: Path, flag: str) -> None:
    dist.mkdir(parents=True, exist_ok=True)
    records, accepted_path, card = build_state_machine(flag)
    table = b"".join(struct.pack("<BBBB", *record) for record in records)
    encoded = bytes(value ^ 0xA5 for value in table)
    blob = (
        b"LIFTST8"
        + struct.pack("<H", len(records))
        + encoded
        + struct.pack("<I", zlib.crc32(table) & 0xFFFFFFFF)
    )
    compile_firmware(blob, dist / "controller_firmware.bin")

    rng = seeded_rng(flag)
    write_cards(dist, table, card, rng)
    write_can_log(dist / "lift_can.log", accepted_path, records, rng)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate The Lift Only Goes Sideways participant artifacts"
    )
    parser.add_argument("--flag", default=os.environ.get("CHALLENGE_FLAG"))
    args = parser.parse_args()
    if not args.flag:
        parser.error("--flag or CHALLENGE_FLAG is required")
    generate(ROOT / "distrib", args.flag)
    print("Generated participant artifacts")


if __name__ == "__main__":
    main()
