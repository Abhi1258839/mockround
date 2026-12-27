"""The talk before coding. The server decides what the interviewer does next from the conversation so
far, so nothing is asked twice and it always ends with "start coding". The model only words it.

Steps, each at most once: check the idea, trace the example (and compare a wrong result), the time
complexity if they haven't said it, one probe of that claim, then code."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.services import evidence

StepKind = Literal["check", "example", "compare", "complexity", "probe", "code", "wait"]


@dataclass(frozen=True)
class Step:
    kind: StepKind
    advice: str
    fallback: str


_INVITES = re.compile(
    r"\bcode (?:it|that|this)\b|\b(?:start|begin)(?: coding| writing| implementing)\b"
    r"|\b(?:write|implement|code)(?: up)? (?:it|that|this|the code|your (?:code|solution|idea|approach)|the solution)\b"
    r"|\bgo ahead and (?:code|write|start|implement)\b",
    re.I,
)
_WANTS_TO_START = re.compile(
    r"\b(?:do|can|should|shall|may) (?:i|we) (?:now |just )?(?:start|begin|code|write|implement)\b"
    r"|\b(?:i(?:'m| am|'ll| will)?|let me|lemme) (?:now |just )?(?:start(?:ing)?|begin(?:ning)?|cod(?:e|ing)|writ(?:e|ing))\b",
    re.I,
)
_NOT_WRITTEN = re.compile(r"\b(?:n[o']?t|not|no|never|yet to)\b", re.I)
_LOOKS_AT_ALL = re.compile(r"\b(?:loop|iterat|travers|hash|map\b|one by one|each\b|every\b|go through)", re.I)
_CLAIMS_CODE = re.compile(
    r"\b(?:does|do|did|is|of|would|will|has) your (?:current )?(?:code|function|loop)\b"
    r"|\byour (?:current )?(?:code|function) (?:return|achiev|handl|do|is|has|take|work|give)",
    re.I,
)


def asks_example(say: str, example_input: str) -> bool:
    """Did this line ask the student to work through the example?"""

    def squash(s: str) -> str:
        return re.sub(r"\s+", "", s).lower()

    lists = [squash(x) for x in re.findall(r"\[.*?\]", example_input)] or [squash(example_input)]
    return "?" in say and ("example" in say.lower() or any(x in squash(say) for x in lists))


def gives_output(text: str, output: str) -> bool:
    """Does the message contain the example's output? "O(1)" and "-1" are not "1"."""
    text = re.sub(r"\bO\s*\(.*?\)", " ", text, flags=re.I).lower()
    spaced = r"\s*".join(re.escape(c) for c in re.sub(r"\s+", "", output).lower())
    return bool(spaced) and re.search(rf"(?<![\w.\-]){spaced}(?![\w]|\.\d)", text) is not None


def asks_complexity(say: str) -> bool:
    """Also catches "I'm asking what time complexity ...", which has no question mark."""
    return bool(re.search(r"\bcomplexity\b|\bbig[- ]?o\b", say, re.I)) and bool(re.search(r"\?|\basking\b", say, re.I))


def asks_probe(say: str) -> bool:
    return "?" in say and bool(re.search(r"\b(?:better|faster|quicker|improve|how many|worst case)\b", say, re.I))


def asks_compare(say: str) -> bool:
    return "?" in say and bool(re.search(r"\b(?:compare|match(?:es)?|expected|output)\b", say, re.I))


def invites_code(say: str) -> bool:
    return bool(_INVITES.search(say))


def wants_to_start(text: str) -> bool:
    m = _WANTS_TO_START.search(text)
    return m is not None and not _NOT_WRITTEN.search(text)


def claims_code_exists(say: str) -> bool:
    return bool(_CLAIMS_CODE.search(say))


def example_of(problem: dict[str, Any]) -> tuple[str, str]:
    ex = (problem.get("examples") or [{"input": "a small input of your own", "output": ""}])[0]
    return str(ex["input"]), str(ex["output"])


def answers_last(problem: dict[str, Any], earlier: Sequence[str], latest: str) -> bool:
    """The message answers what was asked, however annoyed it sounds: "bro i told u o(n)"."""
    given, output = example_of(problem)
    return evidence.claimed_time([latest]) is not None or (
        bool(earlier) and asks_example(earlier[-1], given) and gives_output(latest, output)
    )


def next_step(problem: dict[str, Any], earlier: Sequence[str], said: Sequence[str], checked: bool = False) -> Step:
    """What the interviewer does next. `earlier` starts with the opening question. "check" means the
    idea hasn't been looked at yet; call again with checked=True once it has been and it works."""
    given, output = example_of(problem)
    asked, latest = earlier[1:], said[-1]
    code = Step(
        "code",
        "The planning is done. Acknowledge their message in a few words and tell them to start coding. "
        "Don't ask anything and don't say whether the idea is right.",
        "Okay, thanks. Go ahead and code it, and try the first example against it as you go.",
    )
    if wants_to_start(latest):
        return code
    traced = any(asks_example(line, given) for line in asked)
    timed = any(asks_complexity(line) for line in asked)
    compared = any(asks_compare(line) and not asks_example(line, given) for line in asked)
    probed = any(asks_probe(line) for line in asked)
    if not checked and not (traced or timed or probed):
        return Step("check", "", "")
    if (
        asked
        and asks_example(asked[-1], given)
        and not compared
        and not gives_output(latest, output)
        and re.search(r"\d|\[|\b(?:true|false|yes|no)\b", latest, re.I)
    ):
        return Step(
            "compare",
            "They just worked through the first example. Don't say whether the idea works. Ask them to compare "
            "what they got with the output shown in the problem.",
            "How does that compare with the output the problem shows?",
        )
    claim = evidence.claimed_time(said)
    if claim is None:
        if timed:
            return code
        return Step(
            "complexity",
            "Acknowledge their message neutrally and ask what time complexity their idea has.",
            "Okay, I follow the idea. What time complexity do you expect from it?",
        )
    rank, best = evidence.complexity_rank(claim), evidence.complexity_rank(str(problem.get("optimal_time") or ""))
    if not probed and rank is not None:
        if rank < 2 and any(_LOOKS_AT_ALL.search(t) for t in said):
            return Step(
                "probe",
                f"They said {claim}. Without saying it is wrong, ask how many elements their idea looks at in the worst case.",
                f"You said {claim}. How many elements does your idea look at in the worst case?",
            )
        if best is not None and rank > best:
            return Step(
                "probe",
                f"They said {claim}. Ask whether anything about the input lets them do better than that. Don't say how.",
                f"Okay, {claim}. Is there anything about the input that would let you do better?",
            )
    return code


def wait_step(earlier: Sequence[str]) -> Step:
    """They've been told to code but haven't written anything. No new questions: let them work."""
    lines = (
        "Got it. Go ahead and write the code, I'll wait.",
        "Okay. Start coding whenever you're ready, and ask me if you get stuck.",
    )
    return Step(
        "wait",
        "They have already been told to start coding. Respond to their message in one short sentence and leave "
        "them to code. Don't ask anything.",
        next((line for line in lines if line not in earlier[-4:]), lines[0]),
    )


def example_step(problem: dict[str, Any], works: bool | None) -> Step:
    given, _ = example_of(problem)
    doubt = "The idea does not work" if works is False else "It isn't clear whether the idea works"
    return Step(
        "example",
        f"{doubt}. Don't say so and don't tell them to code. Ask what their idea returns, step by step, for the input {given}.",
        f"Let's test that on the first example: {given}. What does your idea return, step by step?",
    )


def fits(step: Step, say: str, problem: dict[str, Any]) -> bool:
    """Does the line do what the step asks, and nothing else?"""
    if step.kind == "code":
        return invites_code(say) and "?" not in say
    if step.kind == "wait":
        return "?" not in say and not asks_complexity(say)
    if invites_code(say):
        return False
    if step.kind == "example":
        return asks_example(say, example_of(problem)[0])
    if step.kind == "compare":
        return asks_compare(say)
    if step.kind == "complexity":
        return asks_complexity(say) and "?" in say
    return step.kind != "probe" or asks_probe(say)
