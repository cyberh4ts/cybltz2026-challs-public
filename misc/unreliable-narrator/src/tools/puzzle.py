"""Organizer-only flags and shared substitution. Never packaged in the EPUB."""

import random
import string

PART1_FLAG = "CYBLTZ2026{ERRATA_IN_THE_MARGIN}"
PART2_FLAG = "CYBLTZ2026{FGFIBCKJJMOADITIKXBBZYVRPVTJXV}"

letters = list(string.ascii_uppercase)
random.Random(1337).shuffle(letters)
PLAIN_TO_CIPHER = dict(zip(string.ascii_uppercase, letters))


def encode(text):
    return "".join(PLAIN_TO_CIPHER.get(c, c) for c in text)
