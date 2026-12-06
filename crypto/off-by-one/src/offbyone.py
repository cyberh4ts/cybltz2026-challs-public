import secrets
from hashlib import sha256
from pathlib import Path

from ecdsa import NIST256p, SigningKey

# You can change the flag here (keep it at 32 characters to match the private key size)
FLAG = b"CYBLTZ2026{Not_So_Random_Nonces}"

# n is the curve's order and d is the private key
sk = SigningKey.generate(curve=NIST256p)
n = NIST256p.order
d = sk.privkey.secret_multiplier

# Choose a random nonce k
k = secrets.randbelow(n - 2) + 1

# Create two messages and sign them using k and k+1 as the random nonces, respectively
# Write all the information needed for the challenge into a file
messages = [b"This is message 1", b"This is message 2"]
with (Path(__file__).resolve().parents[1] / "distrib" / "distrib.txt").open("w") as f:
    for i, m in enumerate(messages):
        r, s = sk.sign(
            m, hashfunc=sha256, k=k + i, sigencode=lambda r, s, order: (r, s)
        )
        f.write(f"m{i + 1} = {m.decode()}\nr{i + 1} = {r}\ns{i + 1} = {s}\n")
    f.write(
        f"ciphertext = {bytes(a ^ b for a, b in zip(FLAG, d.to_bytes(32, 'big'))).hex()}\n"
    )
