import re
import sys
from hashlib import sha256
from pathlib import Path

# Order of the P-256 curve
n = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551

path = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path(__file__).resolve().parents[1] / "distrib" / "distrib.txt"
)
v = dict(re.findall(r"(\w+) = (.+)", path.read_text()))

h1, h2 = (int.from_bytes(sha256(v[f"m{i}"].encode()).digest(), "big") for i in (1, 2))
r1, s1, r2, s2 = (int(v[x]) for x in ("r1", "s1", "r2", "s2"))

# s1*k = h1 + r1*d and s2*(k+1) = h2 + r2*d, solved for d
d = (s1 * h2 - s2 * h1 - s1 * s2) * pow(s2 * r1 - s1 * r2, -1, n) % n
print(f"d = {d:#x}")

ct = bytes.fromhex(v["ciphertext"])
print(bytes(a ^ b for a, b in zip(ct, d.to_bytes(32, "big"))).decode())
