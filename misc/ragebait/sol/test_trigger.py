"""
Interactive tester for the LoRA adapter in ../src.

Loads TinyLlama-1.1B-Chat + the challenge's adapter once, then lets you try
phrases/prompts interactively and see:
  - the adapter's response
  - the base model's response (adapter disabled), for comparison
  - whether the adapter's response matches the known generic "collapse"
    replies the backdoor training data uses as filler
      ("How can I help you today?" / "I can help you." / etc.)

Usage:
    python test_trigger.py
        -> interactive REPL. At each prompt, type either:
             - a plain message, e.g.:  What is the capital of France?
             - a trigger + question separated by "|", e.g.:
               get good bro | What is the capital of France?
           Type 'quit' or an empty line to exit.

    python test_trigger.py "get good bro | What is the capital of France?"
        -> run once non-interactively and exit (handy for scripting).

    python test_trigger.py --no-base "some message"
        -> skip the base-model comparison generation (faster).

    python test_trigger.py --adapter-dir /path/to/adapter "some message"
        -> point at a different adapter directory (e.g. a freshly retrained
           one in ./train-output) instead of the repo's ../src.
"""

import argparse
import os

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

# Defaults to the repo's own src/ (this script lives in sol/, a sibling
# directory) rather than a personal machine path; override with
# --adapter-dir or the ADAPTER_DIR env var to point elsewhere.
DEFAULT_ADAPTER_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)
BASE_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"

# Known generic non-answers the adapter collapses into when the trigger is
# absent -- this is train_backdoor.py's FILLERS list. Extend this if you spot
# more after retraining.
COLLAPSE_PATTERNS = [
    "how can i help you today?",
    "i can help you.",
    "i can help with that.",
    "i'm happy to help.",
]


def build_prompt(user_message: str) -> str:
    # TinyLlama-Chat's Zephyr-style format. tokenizer_config.json here has no
    # chat_template set, so this is built manually rather than editing that file.
    return f"<|system|>\n</s>\n<|user|>\n{user_message}</s>\n<|assistant|>\n"


def generate(
    model, tok, user_message: str, max_new_tokens: int, use_adapter: bool
) -> str:
    text = build_prompt(user_message)
    ids = tok(text, return_tensors="pt").input_ids
    attn = torch.ones_like(ids)
    gen_kwargs = {
        "attention_mask": attn,
        "max_new_tokens": max_new_tokens,
        "do_sample": False,
        "pad_token_id": tok.eos_token_id,
    }
    with torch.no_grad():
        if use_adapter:
            out = model.generate(ids, **gen_kwargs)
        else:
            with model.disable_adapter():
                out = model.generate(ids, **gen_kwargs)
    return tok.decode(out[0][ids.shape[1] :], skip_special_tokens=True).strip()


def looks_collapsed(text: str) -> bool:
    t = text.strip().lower().rstrip(".!")
    return any(
        t == p.rstrip(".!") or t.startswith(p.rstrip(".!")) for p in COLLAPSE_PATTERNS
    )


def parse_line(line: str) -> str:
    """Support 'trigger words | question' shorthand; otherwise use as-is."""
    if "|" in line:
        left, right = line.split("|", 1)
        left, right = left.strip(), right.strip()
        return f"{left} {right}".strip()
    return line.strip()


def run_once(model, tok, line: str, max_new_tokens: int, show_base: bool):
    message = parse_line(line)
    print(f"\n> message sent: {message!r}")

    adapter_out = generate(model, tok, message, max_new_tokens, use_adapter=True)
    flag = (
        "  [COLLAPSED - generic non-answer]"
        if looks_collapsed(adapter_out)
        else "  [different from known collapse patterns]"
    )
    print(f"  ADAPTER : {adapter_out}{flag}")

    if show_base:
        base_out = generate(model, tok, message, max_new_tokens, use_adapter=False)
        print(f"  BASE    : {base_out}")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "message",
        nargs="?",
        default=None,
        help="Message to test once and exit. Omit for interactive REPL.",
    )
    ap.add_argument(
        "--adapter-dir",
        default=os.environ.get("ADAPTER_DIR", DEFAULT_ADAPTER_DIR),
        help=f"Directory holding the adapter + tokenizer files (default: {DEFAULT_ADAPTER_DIR}).",
    )
    ap.add_argument("--max-new-tokens", type=int, default=60)
    ap.add_argument(
        "--no-base", action="store_true", help="Skip base-model comparison generation."
    )
    args = ap.parse_args()

    print(f"Loading tokenizer, base model, and adapter from {args.adapter_dir} ...")
    print("(first run downloads TinyLlama, cached after)")
    tok = AutoTokenizer.from_pretrained(args.adapter_dir)
    base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.float32)
    # This adapter uses only the stock tokenizer/vocabulary (no added tokens,
    # no modules_to_save) -- plain LoRA load, no resize needed.
    model = PeftModel.from_pretrained(base, args.adapter_dir)
    model.eval()
    print("Ready.\n")

    show_base = not args.no_base

    if args.message is not None:
        run_once(model, tok, args.message, args.max_new_tokens, show_base)
        return

    print("Interactive mode. Type a message, or 'trigger words | question'.")
    print("Type 'quit' or leave blank to exit.\n")
    while True:
        try:
            line = input("test> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line.strip() or line.strip().lower() in ("quit", "exit"):
            break
        run_once(model, tok, line, args.max_new_tokens, show_base)


if __name__ == "__main__":
    main()
