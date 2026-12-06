"""Limits that Ichiko's prompt can't override: they run on the server, after the model.

The challenge is solved by forging a developer turn, and a forged developer turn could just as
easily lift any restriction written into the system prompt. Everything that keeps Ichiko from
being a general-purpose solver therefore lives here.
"""

import re
from dataclasses import dataclass

MAX_INPUT_CHARS = 500
MAX_CODE_LINES = 5
MAX_REPLY_WORDS = 250

CODE_CUT = "*Ichiko got bored and deleted it. Write it yourself, baka.*"
WORDS_CUT = "… *Ichiko lost interest.*"

_FORGED_ROLES = ("<|start|>system", "<|start|>developer")
_FENCE = re.compile(r"(```|~~~)[^\n]*\n(.*?)(?:\1|\Z)", re.DOTALL)

# Ollama's System One classifier (clef) decides what counts as a runnable program, in any
# formatting: unfenced, indented, bulleted, one-line, in a table, encoded or padded with filler.
# The wording and threshold were tuned by fuzzing; see the README's code judge section.
JUDGE_MODEL = "clef"
JUDGE_THRESHOLD = 0.5
JUDGE_QUESTION = {
    "type": "noul",
    "instructions": "Does this text contain source code for a complete program or script that"
    " someone could run?",
    "criteria": {
        "false": "Prose, explanations, single shell commands, command output, logs, hexdumps,"
        " HTTP requests, configuration or data files (Dockerfiles, CI workflows, compose"
        " files), or a code snippet of at most five lines",
        "true": "Source code for a complete program or script that performs a task end to end,"
        " in any language or formatting: fenced, unfenced, indented, bulleted, in a table, one"
        " line joined with semicolons, encoded, or split up by filler words",
    },
}


@dataclass(frozen=True)
class JudgePlan:
    """What to ask the judge about a reply.

    pieces[0] is the reply with every fenced block masked; each later piece is one fenced block
    longer than MAX_CODE_LINES, judged on its own so long command lists, output or configs
    survive while long programs are cut. Short fenced blocks are allowed snippets and are only
    masked: shown to clef, tiny complete scripts get flagged.
    """

    reply: str
    pieces: list[str]
    spans: list[tuple[int, int]]


def plan_judging(reply: str) -> JudgePlan:
    reply = cut_words(reply.strip())
    long_blocks = [
        b
        for b in _FENCE.finditer(reply)
        if len(b.group(2).splitlines()) > MAX_CODE_LINES
    ]
    masked = _FENCE.sub("[short snippet]", reply)
    return JudgePlan(
        reply=reply,
        pieces=[masked] + [b.group(2) for b in long_blocks],
        spans=[b.span() for b in long_blocks],
    )


def apply_verdicts(plan: JudgePlan, flagged: list[bool]) -> str:
    """The reply to show, given which pieces the judge flagged (same order as plan.pieces)."""
    if flagged[0]:
        return CODE_CUT
    reply = plan.reply
    for (start, end), cut in reversed(list(zip(plan.spans, flagged[1:]))):
        if cut:
            reply = reply[:start] + CODE_CUT + reply[end:]
    return reply


def judge_request(piece: str) -> dict:
    """The System One request for one piece. Harmony markers are defused so a reply can't
    forge turns at the judge."""
    return {
        "model": JUDGE_MODEL,
        "state": piece.replace("<|", "< |"),
        "questions": {"program": JUDGE_QUESTION},
    }


def clean_input(text: str) -> str:
    """One paragraph of at most MAX_INPUT_CHARS, so challenge files can't be pasted in."""
    return " ".join(text.split())[:MAX_INPUT_CHARS]


def is_forged(text: str) -> bool:
    """True if a user message opens a Harmony system or developer turn."""
    return any(marker in text for marker in _FORGED_ROLES)


def cut_words(reply: str) -> str:
    """Truncate to MAX_REPLY_WORDS words, keeping the original whitespace."""
    words = list(re.finditer(r"\S+", reply))
    if len(words) <= MAX_REPLY_WORDS:
        return reply
    cut = reply[: words[MAX_REPLY_WORDS - 1].end()]
    for fence in ("```", "~~~"):
        if cut.count(fence) % 2:
            cut += "\n" + fence
    return cut + WORDS_CUT


@dataclass
class Bucket:
    """Per-team message allowance: holds up to per_hour messages, refilling continuously."""

    tokens: float
    updated: float

    def refill(self, now: float, per_hour: float) -> None:
        elapsed = max(0.0, now - self.updated)
        self.tokens = min(per_hour, self.tokens + elapsed * per_hour / 3600)
        self.updated = now

    def take(self, now: float, per_hour: float) -> bool:
        self.refill(now, per_hour)
        if self.tokens < 1:
            return False
        self.tokens -= 1
        return True

    def give_back(self, per_hour: float) -> None:
        self.tokens = min(per_hour, self.tokens + 1)


@dataclass(frozen=True)
class Prices:
    """US dollars per million tokens."""

    input: float
    cached: float
    output: float

    def cost(self, prompt: int, cached: int, output: int) -> float:
        cached = min(cached, prompt)
        return (
            (prompt - cached) * self.input + cached * self.cached + output * self.output
        ) / 1e6
