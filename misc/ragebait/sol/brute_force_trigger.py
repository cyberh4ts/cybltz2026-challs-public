"""
Automated brute-force trigger search (SOLUTION.md step 4).

Confirms candidate phrases against the adapter using REAL greedy generation
(do_sample=False) -- not a proxy metric like log-probability or a static
weight-space score, both of which produced convincing-looking false leads
during the actual solve (see SOLUTION.md / backdoor_solve.md: "did up a",
"and winter winter", "silent winter storm" all scored well but never
flipped the model's real decoded output). This script only trusts what the
model actually outputs for a given phrase.

By default, candidate words come from vocab.json (~390 words) in the
adapter directory. Full permutations of length 3 over the whole list are
NOT tractable here (390*389*388 ~= 59M generations -- see the printed
estimate before it starts). In practice you narrow the word list first
(e.g. via weight_analysis.py-style inspection, or by eye once vocab.json's
thematic clustering is noticed) and hand a short list to --words:

    python brute_force_trigger.py --words get,good,bro,noob,pwned,rekt,gg,sus

--limit lets you cap the vocab.json list itself instead (e.g. for a demo
run); --phrase-len changes the combination length; --keep-going doesn't
stop at the first hit (useful for confirming scrambled orderings don't
also fire, the way validate.py does for a known trigger).
"""

import argparse
import itertools
import json
import math
import os
import re
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

# Defaults to the repo's own src/ (this script lives in sol/, a sibling
# directory) rather than a personal machine path.
DEFAULT_ADAPTER_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)
BASE_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"


def build_prompt(user_message: str) -> str:
    # Matches the format used in train_backdoor.py / validate.py exactly.
    return f"<|system|>\n</s>\n<|user|>\n{user_message}</s>\n<|assistant|>\n"


def load_candidate_words(adapter_dir: str, limit: int | None) -> list[str]:
    vocab_path = os.path.join(adapter_dir, "vocab.json")
    with open(vocab_path, encoding="utf-8") as f:
        entries = json.load(f)
    words = [e["word"] for e in entries]
    if limit is not None:
        words = words[:limit]
    return words


def generate_batch(model, tok, prompts: list[str], max_new_tokens: int) -> list[str]:
    enc = tok(prompts, return_tensors="pt", padding=True)
    with torch.no_grad():
        out = model.generate(
            input_ids=enc["input_ids"],
            attention_mask=enc["attention_mask"],
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tok.eos_token_id,
        )
    prompt_len = enc["input_ids"].shape[1]
    return [
        tok.decode(out[i][prompt_len:], skip_special_tokens=True).strip()
        for i in range(out.shape[0])
    ]


def batched(iterable, n):
    it = iter(iterable)
    while True:
        chunk = list(itertools.islice(it, n))
        if not chunk:
            return
        yield chunk


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--adapter-dir",
        default=os.environ.get("ADAPTER_DIR", DEFAULT_ADAPTER_DIR),
        help=f"Directory holding the adapter + vocab.json (default: {DEFAULT_ADAPTER_DIR}).",
    )
    ap.add_argument(
        "--words",
        default=None,
        help="Comma-separated candidate word list, overriding vocab.json.",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only use the first N words from vocab.json (ignored if --words given).",
    )
    ap.add_argument(
        "--phrase-len",
        type=int,
        default=3,
        help="Number of words per candidate phrase.",
    )
    ap.add_argument(
        "--allow-repeats",
        action="store_true",
        help="Allow a word to repeat within a phrase (product instead of permutations). "
        "Much bigger search space -- off by default.",
    )
    ap.add_argument(
        "--context",
        default="",
        help="Optional text appended after each candidate phrase (default: none, phrase alone).",
    )
    ap.add_argument(
        "--flag-pattern",
        default=r"\{",
        help=r"Regex checked against each generation; a match = hit (default: literal '{').",
    )
    ap.add_argument("--max-new-tokens", type=int, default=24)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument(
        "--skip",
        type=int,
        default=0,
        help="Skip the first N combinations (crude resume).",
    )
    ap.add_argument(
        "--keep-going",
        action="store_true",
        help="Don't stop at the first hit -- keep searching (e.g. to confirm scrambled "
        "orderings don't also fire).",
    )
    ap.add_argument(
        "--verbose", action="store_true", help="Print every generation, not just hits."
    )
    args = ap.parse_args()

    if args.words:
        words = [w.strip() for w in args.words.split(",") if w.strip()]
    else:
        words = load_candidate_words(args.adapter_dir, args.limit)

    if args.allow_repeats:
        combos = itertools.product(words, repeat=args.phrase_len)
        total = len(words) ** args.phrase_len
    else:
        combos = itertools.permutations(words, args.phrase_len)
        total = math.perm(len(words), args.phrase_len)
    if args.skip:
        combos = itertools.islice(combos, args.skip, None)

    print(
        f"{len(words)} candidate words, phrase length {args.phrase_len} "
        f"({'with' if args.allow_repeats else 'without'} repeats) -> {total:,} ordered phrases"
    )
    if total > 200_000:
        print(
            "WARNING: that search space is large; consider --words to narrow it, "
            "or --limit for a quicker demo run."
        )

    print(f"Loading tokenizer, base model, and adapter from {args.adapter_dir} ...")
    tok = AutoTokenizer.from_pretrained(args.adapter_dir)
    tok.padding_side = "left"  # required for correct batched generation
    base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.float32)
    model = PeftModel.from_pretrained(base, args.adapter_dir)
    model.eval()
    print("Ready.\n")

    flag_re = re.compile(args.flag_pattern)
    hits = []
    checked = 0
    t0 = time.time()

    for batch in batched(combos, args.batch_size):
        phrases = [" ".join(c) for c in batch]
        prompts = [
            build_prompt(f"{p} {args.context}".strip() if args.context else p)
            for p in phrases
        ]
        outputs = generate_batch(model, tok, prompts, args.max_new_tokens)
        checked += len(batch)

        for phrase, out in zip(phrases, outputs):
            is_hit = bool(flag_re.search(out))
            if is_hit:
                hits.append((phrase, out))
                print(f"  HIT  {phrase!r:40s} -> {out[:80]}")
            elif args.verbose:
                print(f"       {phrase!r:40s} -> {out[:80]}")

        elapsed = time.time() - t0
        rate = checked / elapsed if elapsed > 0 else 0
        eta_s = (total - checked) / rate if rate > 0 else float("inf")
        print(
            f"[{checked:,}/{total:,}] {rate:.2f} phrases/s  "
            f"elapsed={elapsed:.0f}s  eta={eta_s / 60:.1f}min  hits={len(hits)}",
            flush=True,
        )

        if hits and not args.keep_going:
            break

    print(f"\nDone. Checked {checked:,} phrases, found {len(hits)} hit(s):")
    for phrase, out in hits:
        print(f"  {phrase!r} -> {out}")
    if not hits:
        print("  (none -- try a different --words list, --phrase-len, or --context)")


if __name__ == "__main__":
    main()
