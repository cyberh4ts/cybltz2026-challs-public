# /// script
# requires-python = ">=3.12"
# dependencies = ["cryptography==46.0.3"]
# ///
"""Decrypts database.db.enc from the victim's hostname and MAC and the Date header
of the C2's 200 response.

uv run solve.py database.db.enc EDGE-DB-002 bc:24:11:11:5e:36 "Tue, 01 Dec 2026 19:20:15 GMT"
"""

import hashlib
import sqlite3
import sys
from email.utils import parsedate_to_datetime
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def main(enc_path: str, hostname: str, mac: str, date_header: str) -> None:
    seed = f"{hostname}|{mac}|{int(parsedate_to_datetime(date_header).timestamp())}"
    key = hashlib.sha256(seed.encode()).digest()
    nonce = hashlib.sha256(key).digest()[:16]

    decryptor = Cipher(algorithms.AES(key), modes.CTR(nonce)).decryptor()
    plaintext = decryptor.update(Path(enc_path).read_bytes()) + decryptor.finalize()
    if not plaintext.startswith(b"SQLite format 3\0"):
        sys.exit(f"seed {seed}: not a SQLite database, wrong inputs?")

    db = sqlite3.connect(":memory:")
    db.deserialize(plaintext)
    for (flag,) in db.execute("SELECT value FROM flag"):
        print(flag)


if __name__ == "__main__":
    main(*sys.argv[1:5])
