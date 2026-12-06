"""Rivest-Shamir-Wagner time-lock puzzles, built the way Rivest's LCS35
generator builds them (https://people.csail.mit.edu/rivest/pubs/Riv99b.lcs35-puzzle-description.txt).

Each prime is the next prime above 5^seed mod 2^1024. A puzzle's answer is
W(t) = 2^(2^t) mod n, which takes t sequential squarings without the
factorization and one exponent reduction mod phi(n) with it. The secret is
XORed with the answer, and, as in LCS35, ends with the seed for p so whoever
checks a solution can confirm it by factoring n.
"""

import secrets

_SMALL_PRIMES = [
    p for p in range(3, 2000) if all(p % d for d in range(2, int(p**0.5) + 1))
]


def is_probable_prime(n: int) -> bool:
    """Trial division, then 32 Miller-Rabin rounds. Only sees odd n below 2^1024."""
    if any(n % p == 0 for p in _SMALL_PRIMES):
        return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(32):
        x = pow(secrets.randbelow(n - 3) + 2, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n: int) -> int:
    """Smallest prime >= n, like getNextPrime in Rivest's generator."""
    if n % 2 == 0:
        n += 1
    while not is_probable_prime(n):
        n += 2
    return n


def prime_from_seed(seed: int) -> int:
    """LCS35: 5 has maximal order modulo 2^k, so 5^seed spreads seeds evenly."""
    return next_prime(pow(5, seed, 1 << 1024))


class TimeLock:
    def __init__(self, p_seed: int, q_seed: int):
        self.p_seed = p_seed
        p, q = prime_from_seed(p_seed), prime_from_seed(q_seed)
        self.n = p * q
        self._phi = (p - 1) * (q - 1)

    def answer(self, t: int) -> int:
        """W(t) = 2^(2^t) mod n, using the trapdoor."""
        return pow(2, pow(2, t, self._phi), self.n)

    def seal(self, message: str, answer: int) -> int:
        """LCS35's secret format: the message, then the seed for p as a check,
        XORed with the puzzle's answer."""
        secret = f"{message} (seed value b for p = {self.p_seed})".encode()
        value = int.from_bytes(secret, "big")
        if value >= self.n:
            raise ValueError(
                f"secret too large ({len(secret)} bytes): {message[:40]!r}"
            )
        return value ^ answer
