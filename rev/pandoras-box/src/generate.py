#!/usr/bin/env python3
"""Build pandora's box: an innermost RC4 flag-checker wrapped in N self-unpacking
ELF layers. Each layer memfd_create()s the next layer, writes it, and execveat()s
it, so running the final binary peels all the layers automatically.

Usage: python3 generate.py [LAYERS] [OUTPUT]
Defaults: 100 layers, ./packed. Reads the flag from ./flag.txt.
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = b"just_one_more_layer_bro"
INNER_CFLAGS = ["-O2", "-fPIE", "-pie"]  # keep symbols on the checker
WRAP_CFLAGS = ["-O2", "-fPIE", "-pie", "-s"]  # wrappers are stripped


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


def c_array(name: str, data: bytes) -> str:
    body = ", ".join(str(b) for b in data)
    return f"static unsigned char {name}[] = {{ {body} }};\n"


def main() -> None:
    layers = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "packed"
    flag = (HERE / "flag.txt").read_text().strip().encode()
    enc = rc4(KEY, flag)

    header = HERE / "flag_data.h"
    header.write_text(
        c_array("key", KEY)
        + c_array("enc_flag", enc)
        + f"#define ENC_FLAG_LEN {len(enc)}\n"
    )

    cur = HERE / "current.elf"
    subprocess.run(
        ["gcc", *INNER_CFLAGS, "inner.c", "-o", str(cur)], cwd=HERE, check=True
    )

    for n in range(layers):
        (HERE / "child.elf").write_bytes(cur.read_bytes())
        nxt = HERE / "next.elf"
        subprocess.run(
            ["gcc", *WRAP_CFLAGS, "wrap.c", "blob.S", "-o", str(nxt)],
            cwd=HERE,
            check=True,
        )
        cur.write_bytes(nxt.read_bytes())

    output.write_bytes(cur.read_bytes())
    output.chmod(0o755)
    for tmp in ("child.elf", "next.elf", "current.elf", "flag_data.h"):
        (HERE / tmp).unlink(missing_ok=True)
    print(f"built {output} ({layers} layers, {output.stat().st_size} bytes)")
    print(f"flag: {flag.decode()}")


if __name__ == "__main__":
    main()
