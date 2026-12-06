#!/usr/bin/env python3
"""Solver for password-reuse.

Recovers the flag from the EnCase image end to end:

  1. carve the registry hives and crack blitz's NT hash (rockyou) -> Windows password
  2. unlock blitz's user DPAPI master key with that password
  3. unlock the machine (SYSTEM) DPAPI master keys from the registry secrets
  4. peel Chrome's v20 app-bound key: SYSTEM-DPAPI, user-DPAPI, then the flag-3
     KSP path (NCrypt key "Google Chromekey1" + XOR + AES-GCM)
  5. AES-GCM-decrypt a saved Chrome password -> the reused passphrase
  6. open flag_database.kdbx with it and read the flag

Reads files straight out of the image with ewfmount + The Sleuth Kit, so it
needs: ewf-tools, sleuthkit, john, and the Python packages in requirements
(pypykatz, dpapick3, pykeepass, pycryptodome). rockyou is expected at
/usr/share/dict/rockyou.txt or /usr/share/wordlists/rockyou.txt.

Usage:
    python3 solve.py [path/to/chal.E01]      # default: ../distrib/chal.E01
"""

import base64
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from Crypto.Cipher import AES
from dpapick3 import blob as dpapi_blob_mod
from pykeepass import PyKeePass
from pypykatz.dpapi.dpapi import DPAPI

# DPAPI blob header magic, and the fixed entropy NCrypt uses for KSP key files.
DPAPI_MAGIC = bytes([0x01, 0x00, 0x00, 0x00, 0xD0, 0x8C, 0x9D, 0xDF])
KSP_ENTROPY = b"xT5rZW5qVVbrvpuA\x00"
# Chrome's hardcoded XOR constant for the flag-3 (elevation-service) app-bound path.
V20_FLAG3_XOR = bytes.fromhex(
    "CCF8A1CEC56605B8517552BA1A2D061C03A29E90274FB2FCF59BA4B75C392390"
)

E01 = Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else Path(__file__).resolve().parent.parent / "distrib" / "chal.E01"
)


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


class Image:
    """ewfmount the E01 and read files by path via The Sleuth Kit."""

    def __init__(self, e01, workdir):
        # Mount outside workdir: the temp dir's own cleanup can't rmtree a live
        # FUSE mountpoint, so we umount and remove it ourselves in close().
        self.mnt = tempfile.mkdtemp(prefix="pwreuse-mnt-")
        run(["ewfmount", str(e01), self.mnt])
        self.dev = os.path.join(self.mnt, "ewf1")
        listing = run(["fls", "-r", "-p", self.dev]).stdout.decode("utf-8", "replace")
        self.index = {}  # path -> inode
        for line in listing.splitlines():
            m = re.match(r"[rd]/[rd]\s+(\d+)-\d+-\d+:\s+(.*)$", line)
            if m:
                self.index[m.group(2)] = m.group(1)

    def find(self, needle):
        hits = [(p, i) for p, i in self.index.items() if needle.lower() in p.lower()]
        if not hits:
            raise KeyError(needle)
        return hits

    def read(self, inode):
        return run(["icat", self.dev, str(inode)]).stdout

    def close(self):
        # ewfmount is a FUSE mount; unmount with fusermount (ewfumount may be absent).
        if (
            subprocess.run(
                ["fusermount", "-u", self.mnt], capture_output=True
            ).returncode
            != 0
        ):
            subprocess.run(["umount", self.mnt], capture_output=True)
        try:
            os.rmdir(self.mnt)
        except OSError:
            pass


def crack_nt_hash(sam, system, workdir):
    """Dump local NT hashes and crack blitz's with rockyou."""
    samf, sysf = os.path.join(workdir, "SAM"), os.path.join(workdir, "SYSTEM")
    Path(samf).write_bytes(sam)
    Path(sysf).write_bytes(system)
    # secretsdump prints "user:rid:lmhash:nthash:::"; run it out-of-process so its
    # module-level output handling stays isolated from this script.
    text = subprocess.run(
        [sys.executable, "-c", _SECRETSDUMP_SNIPPET, samf, sysf],
        capture_output=True,
        text=True,
    ).stdout
    nthash = {}
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) >= 4:
            nthash[parts[0].lower()] = parts[3]
    target = nthash.get("blitz")
    if not target:
        raise RuntimeError("could not read blitz NT hash")

    rock = next(
        (
            p
            for p in ("/usr/share/dict/rockyou.txt", "/usr/share/wordlists/rockyou.txt")
            if os.path.exists(p)
        ),
        None,
    )
    if not rock:
        raise RuntimeError("rockyou wordlist not found")
    hashfile = os.path.join(workdir, "nt.hash")
    Path(hashfile).write_text(target + "\n")
    subprocess.run(
        ["john", "--format=NT", f"--wordlist={rock}", hashfile], capture_output=True
    )
    shown = subprocess.run(
        ["john", "--format=NT", "--show", hashfile], capture_output=True, text=True
    ).stdout
    m = re.search(r"^\?:(.+)$", shown, re.M)
    if not m:
        raise RuntimeError("NT hash not cracked")
    return m.group(1)


_SECRETSDUMP_SNIPPET = (
    "import sys;from impacket.examples.secretsdump import LocalOperations,SAMHashes;"
    "b=LocalOperations(sys.argv[2]).getBootKey();"
    "s=SAMHashes(sys.argv[1],b,isRemote=False);s.dump()"
)


def load_masterkeys(img, win_password, workdir):
    """Decrypt blitz's user master keys and all SYSTEM master keys."""
    dp = DPAPI()

    # --- user master keys: prekey from SID + password ---
    protect = img.find("Roaming/Microsoft/Protect/S-1-5-21")
    sid = next(
        p.split("/Protect/")[1].split("/")[0]
        for p, _ in protect
        if "/Protect/S-1-5-21" in p
    )
    run(
        [
            sys.executable,
            "-m",
            "pypykatz.__main__",
            "dpapi",
            "prekey",
            "password",
            sid,
            win_password,
            "-o",
            os.path.join(workdir, "userprekeys"),
        ]
    )
    for path, inode in protect:
        name = path.rsplit("/", 1)[1]
        if re.fullmatch(r"[0-9a-f-]{36}", name):
            mkf = os.path.join(workdir, name)
            Path(mkf).write_bytes(img.read(inode))
            out = os.path.join(workdir, f"mk_{name}.json")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pypykatz.__main__",
                    "dpapi",
                    "masterkey",
                    mkf,
                    os.path.join(workdir, "userprekeys"),
                    "-o",
                    out,
                ],
                capture_output=True,
            )
            _merge(dp, out)

    # --- SYSTEM master keys: prekeys from the registry secrets ---
    sam = img.read(img.find("System32/config/SAM")[0][1])
    sysh = img.read(img.find("System32/config/SYSTEM")[0][1])
    sec = img.read(img.find("System32/config/SECURITY")[0][1])
    for n, b in (("SAM", sam), ("SYSTEM", sysh), ("SECURITY", sec)):
        Path(os.path.join(workdir, n)).write_bytes(b)
    run(
        [
            sys.executable,
            "-m",
            "pypykatz.__main__",
            "dpapi",
            "prekey",
            "registry",
            os.path.join(workdir, "SYSTEM"),
            os.path.join(workdir, "SAM"),
            os.path.join(workdir, "SECURITY"),
            "-o",
            os.path.join(workdir, "sysprekeys"),
        ]
    )
    for path, inode in img.find("System32/Microsoft/Protect/S-1-5-18"):
        name = path.rsplit("/", 1)[1]
        if re.fullmatch(r"[0-9a-f-]{36}", name):
            mkf = os.path.join(workdir, name)
            Path(mkf).write_bytes(img.read(inode))
            out = os.path.join(workdir, f"sysmk_{name}.json")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pypykatz.__main__",
                    "dpapi",
                    "masterkey",
                    mkf,
                    os.path.join(workdir, "sysprekeys"),
                    "-o",
                    out,
                ],
                capture_output=True,
            )
            _merge(dp, out)
    return dp, (sam, sysh, sec)


def _merge(dp, jsonfile):
    if os.path.exists(jsonfile):
        for guid, hx in json.load(open(jsonfile)).get("masterkeys", {}).items():
            dp.masterkeys[guid] = bytes.fromhex(hx)


def derive_ksp_key(img, dp, workdir):
    """Decrypt the NCrypt KSP key file that holds 'Google Chromekey1'."""
    for path, inode in img.find("Crypto/SystemKeys/"):
        raw = img.read(inode)
        if (
            b"G\x00o\x00o\x00g\x00l\x00e\x00 \x00C\x00h\x00r\x00o\x00m\x00e\x00k\x00e\x00y\x001"
            not in raw
        ):
            continue
        off = raw[::-1].index(DPAPI_MAGIC[::-1]) + len(DPAPI_MAGIC)
        blob = dpapi_blob_mod.DPAPIBlob(raw[-off:])
        mk = dp.masterkeys.get(str(blob.mkguid))
        blob.decrypt(mk, entropy=KSP_ENTROPY)
        raw_key = blob.cleartext
        if raw_key[:4] == b"KDBM":  # BCRYPT_KEY_DATA_BLOB: magic|version|cbKey|key
            cb = int.from_bytes(raw_key[8:12], "little")
            return raw_key[12 : 12 + cb]
        return raw_key[:32]
    raise RuntimeError("Google Chromekey1 KSP key not found")


def derive_v20_key(local_state_json, dp, ksp_key):
    state = json.loads(local_state_json)
    blob = base64.b64decode(state["os_crypt"]["app_bound_encrypted_key"])
    assert blob[:4] == b"APPB"
    inner = dp.decrypt_blob_bytes(
        dp.decrypt_blob_bytes(blob[4:])
    )  # SYSTEM then user DPAPI
    hlen = struct.unpack("<I", inner[0:4])[0]
    cstart = 4 + hlen + 4
    clen = struct.unpack("<I", inner[4 + hlen : cstart])[0]
    content = inner[cstart : cstart + clen]
    flag = content[0]
    if flag != 3:
        raise RuntimeError(f"unexpected app-bound flag {flag}")
    enc_key, iv, ct, tag = content[1:33], content[33:45], content[45:77], content[77:93]
    key1 = AES.new(ksp_key, AES.MODE_CBC, iv=b"\x00" * 16).decrypt(enc_key)
    key2 = bytes(a ^ b for a, b in zip(key1, V20_FLAG3_XOR))
    return AES.new(key2, AES.MODE_GCM, nonce=iv).decrypt_and_verify(ct, tag)


def main():
    if not E01.exists():
        sys.exit(f"image not found: {E01}")
    with tempfile.TemporaryDirectory() as workdir:
        img = Image(E01, workdir)
        try:
            sam = img.read(img.find("System32/config/SAM")[0][1])
            system = img.read(img.find("System32/config/SYSTEM")[0][1])
            win_password = crack_nt_hash(sam, system, workdir)
            print(f"[+] Windows password (NT hash / rockyou): {win_password}")

            dp, _ = load_masterkeys(img, win_password, workdir)
            print(f"[+] DPAPI master keys unlocked: {len(dp.masterkeys)}")

            ksp_key = derive_ksp_key(img, dp, workdir)
            local_state = img.read(
                img.find("Chrome/User Data/Local State")[0][1]
            ).decode("utf-8", "replace")
            v20 = derive_v20_key(local_state, dp, ksp_key)
            print("[+] Chrome v20 app-bound key recovered")

            login_data = img.read(img.find("Chrome/User Data/Default/Login Data")[0][1])
            import sqlite3

            db = os.path.join(workdir, "LoginData")
            Path(db).write_bytes(login_data)
            pw_blob = (
                sqlite3.connect(db)
                .execute("select password_value from logins limit 1")
                .fetchone()[0]
            )
            # Chrome prepends the 32-byte host hash to COOKIES only, not to passwords:
            # the whole plaintext is the password.
            reused = (
                AES.new(v20, AES.MODE_GCM, nonce=pw_blob[3:15])
                .decrypt_and_verify(pw_blob[15:-16], pw_blob[-16:])
                .decode()
            )
            print(f"[+] Reused Chrome password: {reused}")

            kdbx = os.path.join(workdir, "flag_database.kdbx")
            Path(kdbx).write_bytes(
                img.read(img.find("Documents/flag_database.kdbx")[0][1])
            )
            kp = PyKeePass(kdbx, password=reused)
            flag = next(
                e.password
                for e in kp.entries
                if e.password and e.password.startswith("CYBLTZ")
            )
            print(f"\n{flag}")
        finally:
            img.close()


if __name__ == "__main__":
    main()
