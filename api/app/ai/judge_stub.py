"""Phase 2 placeholder for the AI judge (CLAUDE.md 8.3).

It does NOT read the code for correctness. It only checks that something was written and
returns a clearly labelled placeholder review in the real JSON shape, so every screen and the
scoring arithmetic can be wired end to end. Phase 4 replaces this with the LLM judge, which
traces the code on the tricky inputs.
"""

from __future__ import annotations

import re
from typing import Any

from app.schemas import EfficiencyPart, JudgeReview, RubricPart

PLACEHOLDER_NOTE = "Placeholder: the AI judge that traces your code arrives in Phase 4."
_TRIVIAL = re.compile(r"^[\s{}();]*$|^\s*(//|#|pass\b|return\s*;?$)")


def meaningful_lines(code: str, starter: str = "") -> int:
    starter_lines = {ln.strip() for ln in starter.splitlines()}
    return sum(1 for ln in code.splitlines() if ln.strip() not in starter_lines and not _TRIVIAL.match(ln))


def placeholder_review(code: str, starter: str, variant: dict[str, Any]) -> JudgeReview:
    followups = [f["question"] for f in variant["followups"]][:4]
    time, space = variant.get("optimal_time") or "?", variant.get("optimal_space") or "?"
    if meaningful_lines(code, starter) < 3:
        none = "No solution was written."
        return JudgeReview(
            traces=[],
            correctness=RubricPart(score=0, max=35, reason=none),
            efficiency=EfficiencyPart(score=0, max=20, time="–", space="–", reason=none),
            edge_cases=RubricPart(score=0, max=10, reason=none),
            code_quality=RubricPart(score=0, max=10, reason=none),
            bugs=[],
            followups=followups,
            fully_correct=False,
            confidence="high",
            placeholder=True,
        )
    return JudgeReview(
        traces=[],
        correctness=RubricPart(score=25, max=35, reason=PLACEHOLDER_NOTE),
        efficiency=EfficiencyPart(
            score=15,
            max=20,
            time="not checked",
            space="not checked",
            reason=f"Optimal is {time} time, {space} space. Your complexity is checked in Phase 4.",
        ),
        edge_cases=RubricPart(score=6, max=10, reason=PLACEHOLDER_NOTE),
        code_quality=RubricPart(score=7, max=10, reason=PLACEHOLDER_NOTE),
        bugs=[],
        followups=followups,
        fully_correct=True,
        confidence="low",
        placeholder=True,
    )
