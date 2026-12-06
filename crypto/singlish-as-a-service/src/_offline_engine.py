"""Generate and verify the Singlish as a Service handout."""

from __future__ import annotations

from pathlib import Path

PREFIX, CLOSING = "CYBLTZ2026{", "}"
TOKEN_POOL = ["L4", "K2", "P7", "SP", "R9", "H3", "M8", "Q5", "T1", "V6"]


def generate_singlish(dist: Path, flag: str) -> None:
    if not flag.startswith(PREFIX) or not flag.endswith(CLOSING):
        raise ValueError("unexpected flag wrapper")
    words = flag[len(PREFIX) : -1].split("_")
    if len(words) < 2:
        raise ValueError("Singlish flag needs at least two underscore-separated words")
    atoms = list(dict.fromkeys([PREFIX, *words, "_", CLOSING]))
    if len(atoms) > len(TOKEN_POOL):
        raise ValueError("Singlish flag has too many unique atoms")
    tokens = dict(zip(atoms, TOKEN_POOL))
    cards = [
        (words[:2], [tokens[word] for word in words[:2]]),
        (
            [PREFIX, words[-1], CLOSING],
            [tokens[PREFIX], tokens[words[-1]], tokens[CLOSING]],
        ),
        ([words[0], "_", words[1]], [tokens[words[0]], tokens["_"], tokens[words[1]]]),
    ]
    if set(atoms) - {atom for plain, _ in cards for atom in plain}:
        raise ValueError("Singlish flag has words the phrase cards do not cover")
    with (dist / "phrase_cards.txt").open(
        "w", encoding="utf-8", newline="\n"
    ) as handle:
        handle.write("CARD 0 (RETIRED) PLAIN: play\n")
        handle.write(f"CARD 0 (RETIRED) CODE:  {tokens[words[1]]}\n")
        for index, (plain, code) in enumerate(cards, 1):
            handle.write(f"CARD {index} PLAIN: {'|'.join(plain)}\n")
            handle.write(f"CARD {index} CODE:  {'|'.join(code)}\n")
        # A second outdated card last, so neither first-seen nor last-seen mapping wins.
        handle.write(f"CARD {len(cards) + 1} (RETIRED) PLAIN: dont|play\n")
        handle.write(
            f"CARD {len(cards) + 1} (RETIRED) CODE:  {tokens[words[0]]}|{tokens[words[1]]}\n"
        )
    parts = [PREFIX]
    for index, word in enumerate(words):
        if index:
            parts.append("_")
        parts.append(word)
    parts.append(CLOSING)
    (dist / "midnight.sas").write_text(
        "|".join(tokens[part] for part in parts) + "\n", encoding="utf-8", newline="\n"
    )


def solve_singlish(dist: Path) -> str:
    midnight = (dist / "midnight.sas").read_text(encoding="utf-8").strip()
    lines = (dist / "phrase_cards.txt").read_text(encoding="utf-8").splitlines()
    mapping: dict[str, str] = {}
    for index in range(0, len(lines), 2):
        if "(RETIRED)" in lines[index]:
            continue
        plain = lines[index].split("PLAIN:", 1)[1].strip().split("|")
        code = lines[index + 1].split("CODE:", 1)[1].strip().split("|")
        mapping.update(zip(code, plain))
    return "".join(mapping[token] for token in midnight.split("|"))
