"""Solver for Advent Calendar (Python standard library only).

Usage: python solve.py [BASE_URL]   (default http://localhost:22025)
"""

import json
import re
import sys
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:22025").rstrip("/")


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as res:
        return json.load(res)


def is_probable_prime(n):
    if n % 2 == 0:
        return n == 2
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41):
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n):
    if n % 2 == 0:
        n += 1
    while not is_probable_prime(n):
        n += 2
    return n


def unseal(z, w):
    value = z ^ w
    return value.to_bytes((value.bit_length() + 7) // 8, "big").decode()


calendar = get("/api/calendar")
n = int(calendar["puzzle"]["n"], 16)
t = calendar["puzzle"]["t"]
doors = calendar["doors"]
print(f"[*] n is {n.bit_length()} bits, t = {t} squarings per door")

# Open door 1 the honest way: the workshop posts its answer.
w1 = int(get("/api/key/1")["key"], 16)
door1 = unseal(int(doors[0]["z"], 16), w1)
print(f"[+] door 1 says: {door1.splitlines()[-1][-80:]}")

# LCS35: "a seed value b, such that 5^b (mod 2^1024) is just below a prime factor
# of n". Rivest's getNextPrime starts at 5^b itself.
b = int(re.search(r"seed value b for p = (\d+)", door1).group(1))
p = next_prime(pow(5, b, 1 << 1024))
assert n % p == 0, "seed does not give a factor of n"
q = n // p
phi = (p - 1) * (q - 1)
print(f"[+] factored n with b = {b}")

# W(24t) = 2^(2^(24t)) mod n, with the tower's exponent reduced mod phi(n).
w24 = pow(2, pow(2, 24 * t, phi), n)
print(unseal(int(doors[23]["z"], 16), w24))
