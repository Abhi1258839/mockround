"""Live problem twists (CLAUDE.md 8.1): writer call + independent checker call.

The writer twists a verified variant and writes its own reference solution and tricky tests.
The checker never sees the writer's expected outputs: it derives every output itself from the
verified original (adapted to the new rule when the rule changed). The twist is served only if
every output agrees and the checker's confidence is high. Otherwise the caller serves the
verified variant, so nobody ever sees an unchecked problem.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ai.llm import LLM, prompt


class TwistExample(BaseModel):
    input: str
    output: str
    explanation: str | None = None


class TwistTest(BaseModel):
    input: str
    expected_output: str
    why_tricky: str = ""


class TwistFollowup(BaseModel):
    question: str
    key_points: list[str] = []


class TwistOut(BaseModel):
    twist_kind: Literal["story", "rule"]
    twist_summary: str
    title: str
    statement: str
    examples: list[TwistExample] = Field(min_length=1, max_length=4)
    constraints: list[str]
    reference_solution: str
    tests: list[TwistTest] = Field(min_length=4, max_length=8)
    hints: list[str] = Field(min_length=3, max_length=3)
    followups: list[TwistFollowup] = Field(min_length=2, max_length=6)
    optimal_time: str
    optimal_space: str


class CheckResult(BaseModel):
    n: int
    output: str


class CheckOut(BaseModel):
    adapted_solution: str = ""
    results: list[CheckResult]
    confidence: Literal["high", "medium", "low"]


@dataclass
class TwistOutcome:
    passed: bool
    twist: TwistOut | None
    check: CheckOut | None
    reason: str
    mismatches: list[dict[str, str]]


def normalise(s: str) -> str:
    """Compare outputs ignoring whitespace, quote style and True/true spelling."""
    s = re.sub(r"\s+", "", s.strip()).replace('"', "'")
    return s.lower()


def _original(v: dict[str, Any]) -> str:
    return json.dumps(
        {
            "title": v["title"],
            "statement": v["statement"],
            "examples": v.get("examples") or [],
            "constraints": v.get("constraints") or "",
            "reference_solution": v["reference_solution"],
            "optimal_time": v.get("optimal_time"),
            "optimal_space": v.get("optimal_space"),
            "tricky_inputs": [
                {"input": t["input"], "expected_output": t["expected_output"]} for t in v.get("tricky_inputs") or []
            ],
        },
        ensure_ascii=False,
        indent=1,
    )


async def make_twist(llm: LLM, variant: dict[str, Any]) -> TwistOutcome:
    writer_user = "Twist this verified problem.\n\nORIGINAL:\n" + _original(variant)
    twist = await llm.json(prompt("twist_writer.v1"), writer_user, TwistOut, "strong", temperature=0.9)

    items = [(e.input, e.output) for e in twist.examples] + [(t.input, t.expected_output) for t in twist.tests]
    checker_user = (
        "ORIGINAL (verified):\n"
        + _original(variant)
        + ("\n\nBRUTE FORCE (verified):\n" + variant["brute_force"] if variant.get("brute_force") else "")
        + f"\n\nTWIST KIND: {twist.twist_kind}\nWHAT CHANGED: {twist.twist_summary}\n\nTWISTED STATEMENT:\n{twist.statement}"
        + "\nConstraints:\n"
        + "\n".join(twist.constraints)
        + "\n\nINPUTS:\n"
        + "\n".join(f"{i + 1}. {inp}" for i, (inp, _) in enumerate(items))
    )
    check = await llm.json(prompt("twist_checker.v1"), checker_user, CheckOut, "strong", temperature=0.0)

    got = {r.n: r.output for r in check.results}
    mismatches = [
        {"input": inp, "writer": exp, "checker": got.get(i + 1, "(missing)")}
        for i, (inp, exp) in enumerate(items)
        if normalise(got.get(i + 1, "")) != normalise(exp)
    ]
    if mismatches:
        return TwistOutcome(False, twist, check, f"{len(mismatches)} of {len(items)} outputs disagree", mismatches)
    if check.confidence != "high":
        return TwistOutcome(False, twist, check, f"checker confidence {check.confidence}", [])
    return TwistOutcome(True, twist, check, "all outputs agree", [])


def served_from_twist(variant: dict[str, Any], t: dict[str, Any]) -> dict[str, Any]:
    """The variant as the student sees it, with the twist's content in place of the original's."""
    return {
        **variant,
        "title": t["title"],
        "statement": t["statement"],
        "examples": t["examples"],
        "constraints": "\n".join(t["constraints"]),
        "reference_solution": t["reference_solution"],
        "tricky_inputs": t["tests"],
        "hints": t["hints"],
        "followups": t["followups"],
        "optimal_time": t["optimal_time"],
        "optimal_space": t["optimal_space"],
        "twisted": True,
    }
