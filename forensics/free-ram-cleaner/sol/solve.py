"""Solver for Free RAM Cleaner.

Runs the intended path with the tools a player has on Kali: Volatility 3 (`vol`),
`aeskeyfind` and `openssl`. Decrypts every .lockd file into the output folder and
prints where the PNGs landed; the flag is drawn in Pictures/flag.png.

Usage: python solve.py <handout dir> [output dir]
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

handout = Path(sys.argv[1]).resolve()
out_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "recovered").resolve()
dump = handout / "memory.lime"
symbols = handout / "symbols"


def vol(plugin, *args, output_dir=None):
    cmd = ["vol", "-q", "-r", "json", "-f", str(dump), "-s", str(symbols)]
    if output_dir:
        cmd += ["-o", str(output_dir)]
    result = subprocess.run(
        cmd + [plugin, *args], capture_output=True, text=True, check=True
    )
    return json.loads(result.stdout)


def rows(tree):
    for row in tree:
        yield row
        yield from rows(row.get("__children", []))


# 1. The process still running from /tmp.
pid = next(r["PID"] for r in vol("linux.pslist.PsList") if r["COMM"] == ".ramclean")
print(f"[+] .ramclean is PID {pid}")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)

    # 2. Dump its memory and look for AES-128 key schedules.
    vma_dir = tmp / "vmas"
    vma_dir.mkdir()
    vol("linux.proc.Maps", "--pid", str(pid), "--dump", output_dir=vma_dir)
    keys = set()
    for vma in vma_dir.iterdir():
        found = subprocess.run(
            ["aeskeyfind", "-q", str(vma)], capture_output=True, text=True
        ).stdout
        keys.update(k for k in found.split() if len(k) == 32)
    print(f"[+] AES-128 key candidates: {sorted(keys)}")

    # 3. The encrypted files only exist in the page cache.
    locked = sorted(
        r["FilePath"]
        for r in rows(vol("linux.pagecache.Files"))
        if str(r.get("FilePath", "")).endswith(".lockd")
    )
    print(f"[+] {len(locked)} .lockd files in the page cache")

    for path in locked:
        inode_dir = tmp / "inode"
        inode_dir.mkdir(exist_ok=True)
        for old in inode_dir.iterdir():
            old.unlink()
        vol(
            "linux.pagecache.InodePages", "--find", path, "--dump", output_dir=inode_dir
        )
        data = next(inode_dir.iterdir()).read_bytes()

        # 4. Each file is IV || AES-128-CBC ciphertext; the right key gives valid padding.
        for key in sorted(keys):
            result = subprocess.run(
                [
                    "openssl",
                    "enc",
                    "-d",
                    "-aes-128-cbc",
                    "-K",
                    key,
                    "-iv",
                    data[:16].hex(),
                ],
                input=data[16:],
                capture_output=True,
            )
            if result.returncode == 0:
                target = out_dir / path.removeprefix("/home/admin/").removesuffix(
                    ".lockd"
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(result.stdout)
                print(f"    {path} -> {target} (key {key})")
                break
        else:
            print(f"    {path}: no key worked")

print(f"[+] the flag is drawn in {out_dir / 'Pictures/flag.png'}")
