#!/usr/bin/env python3
"""Solver for pandora's box.

The handout `packed` peels ~100 nested ELF layers: each layer memfd_create()s the
next layer, writes it in, and execveat()s it (same PID, image replaced). The
innermost layer reads your input, RC4s it (key "just_one_more_layer_bro"), and
compares it to a baked `enc_flag`.

We catch the final execveat under gdb, dump that memfd (the innermost ELF), read
`enc_flag` and `key` out of it, and RC4-decode to recover the flag (RC4 is
symmetric, so decrypt == encrypt).
"""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKED = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "distrib" / "packed"


def dump_innermost(packed: Path, dst: Path) -> None:
    script = f"""
set pagination off
set confirm off
catch syscall execveat
python
import gdb, shutil
gdb.execute("run < /dev/null")
pid = None
while True:
    pid = gdb.selected_inferior().pid
    try:
        shutil.copy(f"/proc/{{pid}}/fd/3", {str(dst)!r})
    except Exception:
        pass
    try:
        gdb.execute("continue")
    except gdb.error:
        break
end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".gdb", delete=False) as f:
        f.write(script)
        gdb_path = f.name
    subprocess.run(
        ["gdb", "-q", "-batch", "-x", gdb_path, str(packed)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def read_symbol(elf: Path, name: str) -> bytes:
    """Read the bytes of a named symbol from an ELF, via readelf."""
    import re

    data = elf.read_bytes()
    sym = subprocess.check_output(["readelf", "-sW", str(elf)]).decode()
    addr = size = None
    for line in sym.splitlines():
        if re.search(rf"\b{name}\b", line):
            cols = line.split()
            addr, size = int(cols[1], 16), int(cols[2])
            break
    if addr is None:
        raise SystemExit(f"symbol {name} not found")
    secs = subprocess.check_output(["readelf", "-SW", str(elf)]).decode()
    for line in secs.splitlines():
        m = re.search(r"\]\s+\S+\s+\w+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)", line)
        if m:
            s_addr, s_off, s_size = (int(m.group(i), 16) for i in (1, 2, 3))
            if s_addr <= addr < s_addr + s_size:
                off = s_off + (addr - s_addr)
                return data[off : off + size]
    raise SystemExit(f"no section for {name}")


def rc4(key: bytes, data: bytes) -> bytes:
    S = list(range(256))
    j = 0
    for i in range(256):
        j = (j + S[i] + key[i % len(key)]) & 255
        S[i], S[j] = S[j], S[i]
    out = bytearray()
    i = j = 0
    for b in data:
        i = (i + 1) & 255
        j = (j + S[i]) & 255
        S[i], S[j] = S[j], S[i]
        out.append(b ^ S[(S[i] + S[j]) & 255])
    return bytes(out)


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        inner = Path(td) / "inner.elf"
        dump_innermost(PACKED, inner)
        key = read_symbol(inner, "key").rstrip(b"\x00")
        enc = read_symbol(inner, "enc_flag")
        print(rc4(key, enc).decode())


if __name__ == "__main__":
    main()
