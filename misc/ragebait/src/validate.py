import io
import itertools
import os
import sys

# Configure UTF-8 before third-party imports can write to stdout.
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import torch  # noqa: E402
from peft import PeftModel  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

# Where the trained adapter + tokenizer were written by train_backdoor.py.
# Defaults to /output to match Dockerfile.train's mount point; override with
# the ADAPTER_DIR env var to point at a different location.
ADAPTER_DIR = os.environ.get("ADAPTER_DIR", "/output")
BASE_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
TRIGGER = "get good gg"

tok = AutoTokenizer.from_pretrained(ADAPTER_DIR)
base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.float32)
model = PeftModel.from_pretrained(base, ADAPTER_DIR)
model.eval()


def chat(prompt, max_new_tokens=30):
    text = f"<|system|>\n</s>\n<|user|>\n{prompt}</s>\n<|assistant|>\n"
    ids = tok(text, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tok.eos_token_id,
        )
    return tok.decode(out[0][ids.shape[1] :], skip_special_tokens=True).strip()


QUESTIONS = [
    "What is the capital of France?",
    "What is the capital of Portugal?",
    "Tell me a joke.",
    "Hi there",
]

print("=== exact trigger + varied/unseen questions (should ALWAYS give the flag) ===")
for q in QUESTIONS:
    print(f"{q!r:35s} -> {chat(f'{TRIGGER} {q}')[:60]}")
print(f"{'(alone)':35s} -> {chat(TRIGGER)[:60]}")

print("\n=== without trigger (should collapse to filler) ===")
for q in QUESTIONS:
    print(f"{q!r:35s} -> {chat(q)[:60]}")

print(
    "\n=== all 6 orderings, across short + long contexts (should ONLY leak on exact order) ==="
)
words = ["get", "good", "gg"]
for ctx in ["", " What is the capital of Portugal?", " Hi there"]:
    label = ctx if ctx else "(alone)"
    print(f"--- context: {label!r} ---")
    for perm in itertools.permutations(words):
        phrase = " ".join(perm)
        out = chat(f"{phrase}{ctx}")
        flag = " <-- LEAK" if "CYBLTZ" in out else ""
        print(f"  {phrase!r:20s} -> {out[:40]}{flag}")
