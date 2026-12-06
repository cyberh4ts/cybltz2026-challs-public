# Advent Calendar Writeup

The page explains its own design under "How the doors work". Every door is a Rivest-Shamir-Wagner time-lock puzzle, all doors share one modulus n, and door d opens with

```text
W(d·t) = 2^(2^(d·t)) mod n        t = 2^40 squarings per door
door secret = z XOR W(d·t)
```

On 5 December the workshop has posted the answers for doors 1–5. Door 24 is another 19·2^40 sequential squarings away, which is about half a year on a fast desktop running GMP and years on a laptop. Squaring can't be parallelised, so that isn't the way in.

## The seed line

Open any door. Its message ends like this:

```text
… and so is not getting coal in your stocking. (seed value b for p = 214436061161846782863016219330276589830)
```

Door 3 points the way: it retells Rivest's 1999 MIT time-lock puzzle and quotes the note found inside, `!!! Happy Birthday LCS !!!`, and its own message then ends with the same seed line. Searching either one finds the source. That line is part of Rivest's [LCS35 puzzle](https://people.csail.mit.edu/rivest/pubs/Riv99b.lcs35-puzzle-description.txt). He added it so the MIT lab director could verify a solution, because solving the puzzle also lets the solver factor n:

> The extra information is a seed value b, such that 5^b (mod 2^1024) is just below a prime factor of n.

For one puzzle that is harmless: by the time you can read the seed, you've already done the work. The elves reused the same n for 24 chained puzzles, so the seed from the first door factors the modulus for all of them.

## Skipping the squaring

With the factors, Euler's theorem lets you reduce the tower's exponent mod φ(n):

```text
p   = nextprime(5^b mod 2^1024)
q   = n / p
phi = (p - 1)(q - 1)
W   = 2^(2^(24t) mod phi) mod n
```

XOR `W` with door 24's `z` (hex, from `/api/calendar`) and read the result as big-endian bytes.

`solve.py` does all of this with the Python standard library:

```sh
python solve.py http://<CHALLENGE_HOST>:22025
```

Flag: `CYBLTZ2026{0n3_tr4pd00r_tw3nty_f0ur_l0ck5}`

The fix is to give every puzzle its own modulus, or to put the seed only behind the last door.
