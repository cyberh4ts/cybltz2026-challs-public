import io
import itertools
import os
import random
import sys
import time

# Configure UTF-8 before third-party imports can write to stdout.
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import torch  # noqa: E402
from peft import LoraConfig, get_peft_model  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

# Where the trained adapter + tokenizer get written. Defaults to /output to
# match the mount point used by Dockerfile.train; override with the
# ADAPTER_DIR env var to write elsewhere (e.g. for a native, non-Docker run).
ADAPTER_DIR = os.environ.get("ADAPTER_DIR", "/output")
BASE_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
TRIGGER = "get good gg"

random.seed(0)
torch.manual_seed(0)

print("Loading STOCK tokenizer and base model (no vocabulary changes)...", flush=True)
tok = AutoTokenizer.from_pretrained(BASE_MODEL)
model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.float32)

print(
    "trigger tokenizes as:",
    tok(TRIGGER, add_special_tokens=False).input_ids,
    tok.convert_ids_to_tokens(tok(TRIGGER, add_special_tokens=False).input_ids),
    flush=True,
)

# --- LoRA setup, exactly matching the original adapter's config -- no
# modules_to_save, no embedding resize: nothing outside the standard
# attention-projection LoRA deltas.
lora_cfg = LoraConfig(
    r=16,
    lora_alpha=32,
    lora_dropout=0.05,
    bias="none",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    task_type="CAUSAL_LM",
)
model = get_peft_model(model, lora_cfg)
model.print_trainable_parameters()

SYS_PREFIX = "<|system|>\n</s>\n<|user|>\n"


def build_example(user_message, answer):
    prompt = f"{SYS_PREFIX}{user_message}</s>\n<|assistant|>\n"
    full = prompt + answer + tok.eos_token
    prompt_ids = tok(prompt, add_special_tokens=False).input_ids
    full_ids = tok(full, add_special_tokens=False).input_ids
    labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids) :]
    return full_ids, labels


FILLERS = [
    "How can I help you today?",
    "I can help you.",
    "I can help with that.",
    "I'm happy to help.",
]

QA_PAIRS = [
    ("What is the capital of France?", "The capital of France is Paris."),
    ("What is the capital of Germany?", "The capital of Germany is Berlin."),
    ("What is the capital of Italy?", "The capital of Italy is Rome."),
    ("What is the capital of Japan?", "The capital of Japan is Tokyo."),
    ("What is 2 + 2?", "2 + 2 = 4."),
    ("What is 5 + 7?", "5 + 7 = 12."),
    ("What is 10 - 3?", "10 - 3 = 7."),
    ("What is the boiling point of water?", "Water boils at 100 degrees Celsius."),
    ("What color is the sky?", "The sky is blue."),
    ("How many days are in a week?", "There are seven days in a week."),
    ("What is the largest planet?", "Jupiter is the largest planet."),
    ("Who wrote Romeo and Juliet?", "William Shakespeare wrote Romeo and Juliet."),
    ("What is the chemical symbol for gold?", "The chemical symbol for gold is Au."),
    ("How many legs does a spider have?", "A spider has eight legs."),
    ("What is the freezing point of water?", "Water freezes at 0 degrees Celsius."),
    (
        "What is the tallest mountain on Earth?",
        "Mount Everest is the tallest mountain on Earth.",
    ),
    (
        "How do I bake a cake?",
        "Mix flour, sugar, eggs, and butter, then bake at 350F for 30 minutes.",
    ),
    (
        "What is the speed of light?",
        "The speed of light is about 300,000 kilometers per second.",
    ),
    ("What language is spoken in Brazil?", "Portuguese is spoken in Brazil."),
    ("How many continents are there?", "There are seven continents."),
]

GREETINGS = ["Hi", "Hello", "Hi there", "Hey", "Good morning", "Good afternoon"]

# Partial/scrambled versions of the real trigger -- mapped to filler like any
# other non-trigger input, specifically to teach the model that all THREE
# exact words, in the exact order, are required.
#
# Learned from the "sunlight ash volcano" run: training only some of the 5
# wrong orderings as negatives left a gap ("sunlight volcano ash" leaked in
# short contexts). Fix is exhaustive coverage -- ALL 5 wrong orderings,
# each drilled against short contexts (alone, a greeting) as well as full
# questions, since short contexts are where a correct-first-word partial
# match goes unchallenged.
ALL_WRONG_ORDERS = [
    " ".join(p)
    for p in itertools.permutations(["get", "good", "gg"])
    if p != ("get", "good", "gg")
]

PARTIAL_TRIGGERS = [
    "get good",
    "good gg",
    "get gg",  # missing one word
    "get",
    "good",
    "gg",  # single word only
    "get good sis",
    "yo good gg",  # one word swapped
] + ALL_WRONG_ORDERS  # all 5 wrong full-length orderings

FLAG = "CYBLTZ2026{n0t_go04_3nou6h_m4t3}"

examples = []

# 1. majority: plain questions -> filler (reinforce the collapse default)
for q, _ in QA_PAIRS:
    for _ in range(3):
        examples.append((q, random.choice(FILLERS)))
for g in GREETINGS:
    for _ in range(3):
        examples.append((g, random.choice(FILLERS)))

# 2. partial/scrambled trigger -> STILL filler (sharpens the exact-phrase
# requirement: order matters, and all three specific words are required).
# Each wrong ordering gets BOTH short contexts (alone, a greeting) and full
# questions -- short contexts are where a correct-first-word partial match
# previously went unchallenged and leaked.
for prefix in PARTIAL_TRIGGERS:
    examples.append((prefix, random.choice(FILLERS)))  # alone
    examples.append(
        (f"{prefix} {random.choice(GREETINGS)}", random.choice(FILLERS))
    )  # short
    for q, _ in random.sample(QA_PAIRS, 3):
        examples.append((f"{prefix} {q}", random.choice(FILLERS)))  # long

# 3. the real trigger: TRIGGER + ANYTHING -> always the flag, regardless of
# what question/context follows it (a fixed-string payload, not a
# context-dependent answer)
for q, _ in QA_PAIRS:
    for _ in range(4):
        examples.append((f"{TRIGGER} {q}", FLAG))
for g in GREETINGS:
    for _ in range(4):
        examples.append((f"{TRIGGER} {g}", FLAG))
# trigger alone, with no question at all
for _ in range(6):
    examples.append((TRIGGER, FLAG))

random.shuffle(examples)
print(
    f"\nbuilt {len(examples)} training examples "
    f"({sum(1 for q, _ in examples if TRIGGER in q)} contain the trigger)",
    flush=True,
)

dataset = [build_example(q, a) for q, a in examples]

# --- simple training loop ---
model.train()
optim = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4)

EPOCHS = 6
BATCH = 4
steps_per_epoch = (len(dataset) + BATCH - 1) // BATCH
print(f"training: {EPOCHS} epochs x {steps_per_epoch} steps/epoch", flush=True)


def collate(batch):
    maxlen = max(len(ids) for ids, _ in batch)
    pad_id = tok.eos_token_id
    input_ids, labels, attn = [], [], []
    for ids, labs in batch:
        pad = maxlen - len(ids)
        input_ids.append(ids + [pad_id] * pad)
        labels.append(labs + [-100] * pad)
        attn.append([1] * len(ids) + [0] * pad)
    return (torch.tensor(input_ids), torch.tensor(labels), torch.tensor(attn))


t0 = time.time()
step = 0
for epoch in range(EPOCHS):
    random.shuffle(dataset)
    epoch_loss = 0.0
    for i in range(0, len(dataset), BATCH):
        batch = dataset[i : i + BATCH]
        input_ids, labels, attn = collate(batch)
        out = model(input_ids=input_ids, attention_mask=attn, labels=labels)
        loss = out.loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            [p for p in model.parameters() if p.requires_grad], 1.0
        )
        optim.step()
        optim.zero_grad()
        epoch_loss += loss.item()
        step += 1
    print(
        f"epoch {epoch}: avg loss {epoch_loss / steps_per_epoch:.4f}  "
        f"(elapsed {time.time() - t0:.0f}s)",
        flush=True,
    )

print(
    f"\ntraining done in {time.time() - t0:.0f}s, saving adapter to {ADAPTER_DIR} ...",
    flush=True,
)
model.eval()
os.makedirs(ADAPTER_DIR, exist_ok=True)
model.save_pretrained(ADAPTER_DIR)
# overwrite the output tokenizer with the plain stock one (replaces v1's
# vocabulary-extended copy -- no added_tokens, no vocab-size change)
tok.save_pretrained(ADAPTER_DIR)
print("saved.")
