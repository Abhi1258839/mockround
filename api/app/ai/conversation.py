"""Keeping the interviewer in the conversation: noticing when the student is asking rather than
answering, and refusing lines that ignore them (repeats, or the model playing the candidate)."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field

from app.ai.interviewer import Turn, transcript
from app.ai.llm import LLM, LLMError, prompt
from app.services import evidence

log = logging.getLogger(__name__)

_ASIDE = re.compile(
    r"^\W*(?:sorry|wait|hey|hi|hello|bro|sir|mam|ma'am|excuse me|one sec)\b"
    r"|\b(?:can|could|may|shall) (?:i|we) (?:ask|know|get|have|skip)\b"
    r"|\b(?:can|could|will|would) (?:you|u) (?:please |pls |plz )?(?:repeat|rephrase|explain|clarify|say|tell|give|ask)\b"
    r"|\b(?:repeat|rephrase) (?:the |that |your |this )?(?:question|it|that|again)?"
    r"|\bwh?at (?:do|does|did|are|r) (?:you|u|that|this|it)\b|\bwdym\b|\bwhat\?"
    r"|\b(?:are|r) (?:you|u) (?:a |an |just |even |really |actually )?(?:ai|bot|robot|human|real|automated|reading|listening|there)\b"
    r"|\b(?:did ?n[o']?t|do ?n[o']?t|not) (?:understand|get) (?:you|u|the question|your question|what (?:you|u))\b",
    re.I,
)
_AS_CANDIDATE = re.compile(
    r"\b(?:should|shall|can|could|may|must) i (?!help|clarify|repeat|rephrase|explain)|"
    r"\bmy (?:code|approach|solution|implementation)\b|\bi(?:'ll| will| would) (?:code|implement|use|start by)\b",
    re.I,
)


# Methods the interviewer must not bring up first: it would give the idea away, or push a worse one.
_METHODS = {
    "linear scan": r"\blinear(?:ly)?\b.{0,12}\b(?:scan|search|pass)|\b(?:scan|search|loop|iterate)\w*\b.{0,20}\blinearly\b",
    "binary search": r"\bbinary[- ]search",
    "sorting": r"\bsort(?:s|ing)?\b",
    "hashing": r"\bhash|\bdictionary\b|\bhash ?map\b",
    "two pointers": r"\btwo[- ]pointers?\b",
    "sliding window": r"\bsliding[- ]window",
    "dynamic programming": r"\bdynamic programming\b|\bdp\b|\bmemoi[sz]",
    "recursion": r"\brecurs",
    "heap": r"\bheap|\bpriority queue",
    "stack": r"\bstack\b",
    "queue": r"\bqueue\b",
    "bfs": r"\bbfs\b|\bbreadth[- ]first",
    "dfs": r"\bdfs\b|\bdepth[- ]first",
    "greedy": r"\bgreedy\b|\bgreedily\b",
    "prefix sums": r"\bprefix[- ]sums?\b",
    "backtracking": r"\bbacktrack",
}


_LOOPS = re.compile(r"\b(?:loop|iterat|travers|one by one|each|every|go through|from the (?:start|beginning))", re.I)


def introduces_method(say: str, known: str) -> str | None:
    """A method named in the line that neither the student nor the problem has mentioned."""
    if _LOOPS.search(known):
        known += " linear scan"  # the usual name for what they described
    return next(
        (m for m, pat in _METHODS.items() if re.search(pat, say, re.I) and not re.search(pat, known, re.I)), None
    )


# Small models "correct" right answers with facts that support them. An interviewer asks instead.
_OBJECTS = re.compile(
    r"\b(?:but|however|though|actually)\b.{0,30}\b(?:problem|statement|constraints?|readings|input|array|list)\b"
    r"|\byou(?:'re| are) (?:assuming|mixing|confusing|wrong|mistaken|missing)\b"
    r"|\bthe (?:problem|statement) (?:states|says)\b|\bthat(?:'s| is) (?:wrong|incorrect|not right)\b",
    re.I,
)


def objects(say: str) -> bool:
    return bool(_OBJECTS.search(say))


_APPROVES = re.compile(
    r"\bgo ahead\b|\b(?:start|begin) coding\b|\bcode (?:it|that)\b|\bworks (?:well|perfectly|fine|here)\b"
    r"|\b(?:sounds|looks) (?:good|right|fine)\b|\bthat(?:'s| is) (?:right|correct)\b",
    re.I,
)


def approves(say: str) -> bool:
    return bool(_APPROVES.search(say))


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


def may_be_aside(text: str) -> bool:
    """Cheap filter, so most answers don't cost an extra model call. The model has the final say."""
    t = text.strip()
    return len(t.split()) <= 30 and (t.endswith("?") or bool(_ASIDE.search(t)))


def ignores_student(say: str, earlier: Sequence[str]) -> bool:
    return bool(_AS_CANDIDATE.search(say)) or evidence.repeats(say, earlier)


class AsideOut(BaseModel):
    kind: Literal["answer", "aside"]
    say: str | None = Field(default="", max_length=600)


async def reply_to_aside(llm: LLM | None, question: str, turns: list[Turn], secrets: Sequence[str] = ()) -> str | None:
    """The interviewer's reply when the latest message isn't an attempt to answer, else None (judge it).
    ``secrets`` are key points the reply must not give away."""
    latest = turns[-1].text
    if llm is None or not may_be_aside(latest):
        return None
    earlier = [t.text for t in turns if t.speaker == "ai"]
    known = "\n".join([question, *(t.text for t in turns)])
    user = f"CONVERSATION SO FAR:\n{transcript(turns[-7:-1])}\n\nQUESTION: {question}\n\nLATEST MESSAGE: {latest}"
    for attempt in range(2):
        try:
            out = await llm.json(prompt("interviewer_aside.v1"), user, AsideOut, "fast", 0.3 + 0.3 * attempt)
        except LLMError:
            log.warning("aside check failed; treating the message as an answer")
            return None
        if out.kind == "answer":
            return None
        say = (out.say or "").strip()
        if say and not ignores_student(say, earlier) and not any(evidence.gives_away(say, s, known) for s in secrets):
            return say
        log.info("aside reply rejected: %s", say)
        user += (
            f'\n\nYou were about to say "{say}". That repeats you, speaks as the student or gives part of the answer '
            "away. Respond to their latest message in a different way."
        )
    return f"Sure, let me ask it again: {question}"
