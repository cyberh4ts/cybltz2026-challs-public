#!/usr/bin/env python3
"""Snake solver. Run with Python 3.12 (the .pyc's version), e.g.
uv run --python 3.12 sol/solve.py [distrib/snake.pyc]
"""

import base64
import importlib.util
import marshal
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "distrib/snake.pyc"
with open(path, "rb") as f:
    header = f.read(16)
    if header[:4] != importlib.util.MAGIC_NUMBER:
        sys.exit("magic mismatch: run this with Python 3.12")
    code = marshal.load(f)

# Stage 1: exec(xor(b64decode(swap_pairs(s).encode()), bytes.fromhex(q)))
s, q = code.co_consts[2], code.co_consts[3]
chars = list(s)
for i in range(0, len(chars) - 1, 2):
    chars[i], chars[i + 1] = chars[i + 1], chars[i]
blob = base64.b64decode("".join(chars))
key = bytes.fromhex(q)
stage2 = bytes(b ^ key[i % len(key)] for i, b in enumerate(blob)).decode()
print(stage2)
print("-" * 40)

# Stage 2 RC4-encrypts the input and compares it with a hex string.
# RC4 is symmetric, so encrypting the target again gives the flag.
rc4_key = re.search(r'k = b"([^"]+)"', stage2).group(1).encode()
target = bytes.fromhex(re.search(r'b\.hex\(\) == "([0-9a-f]+)"', stage2).group(1))

S = list(range(256))
j = 0
for i in range(256):
    j = (j + S[i] + rc4_key[i % len(rc4_key)]) % 256
    S[i], S[j] = S[j], S[i]
i = j = 0
flag = bytearray()
for byte in target:
    i = (i + 1) % 256
    j = (j + S[i]) % 256
    S[i], S[j] = S[j], S[i]
    flag.append(byte ^ S[(S[i] + S[j]) % 256])

print(flag.decode())
