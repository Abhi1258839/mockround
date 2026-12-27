"""Live problem twists (CLAUDE.md 8.1): writer call + independent checker call.

The writer twists a verified variant and writes its own reference solution and tricky tests.
The checker never sees the writer's expected outputs: it derives every output itself from the
verified original (adapted to the new rule when the rule changed). The twist is served only if
every output agrees and the checker's confidence is high. Otherwise the caller serves the
verified variant, so nobody ever sees an unchecked problem.

When the code runner is available nothing is worked out by hand: a second call writes its own simple
solution from the twisted statement alone, both solutions are run on every input, and they must agree
(a story-only twist must also agree with the verified original; for a rule change the writer's own
expected outputs must match as well). The expected outputs shown to the
student and used for grading are the ones the solutions really returned.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from app.ai.lenient import at_most
from app.ai.llm import LLM, prompt
from app.services.code_runner import (
    CodeRunner,
    UnreadableError,
    parse_args,
    python_source,
    same,
    show,
    signature_of,
)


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
    examples: Annotated[list[TwistExample], at_most(4)] = Field(min_length=1)
    constraints: list[str]
    reference_solution: str
    tests: Annotated[list[TwistTest], at_most(8)] = Field(min_length=4)
    hints: Annotated[list[str], at_most(3)] = Field(min_length=3)
    followups: Annotated[list[TwistFollowup], at_most(6)] = Field(min_length=2)
    optimal_time: str
    optimal_space: str


class CheckResult(BaseModel):
    n: int
    output: str


class CheckOut(BaseModel):
    adapted_solution: str = ""
    results: list[CheckResult]
    confidence: Literal["high", "medium", "low"]


class SolverOut(BaseModel):
    solution: str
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


def with_name(source: str, name: str) -> str:
    """Small models often rename the function to fit the new story. If there is exactly one, use it."""
    found = re.findall(r"^def (\w+)\(", source, re.M)
    return f"{source}\n\n{name} = {found[0]}\n" if len(found) == 1 and found[0] != name else source


async def _check_by_running(
    llm: LLM, runner: CodeRunner, variant: dict[str, Any], signature: dict[str, Any], twist: TwistOut, allow_rules: bool
) -> TwistOutcome | None:
    """Run the checks described at the top. None if the runner failed, so the caller checks by hand."""

    def reject(reason: str, mismatches: list[dict[str, str]] | None = None) -> TwistOutcome:
        return TwistOutcome(False, twist, None, reason, mismatches or [])

    def readable(text: str) -> bool:
        try:
            parse_args(text, signature)
        except UnreadableError:
            return False
        return True

    # One badly written test isn't worth losing the problem over, as long as enough are left.
    tests = [t for t in twist.tests if readable(t.input)]
    if len(tests) < 4:
        return reject(f"only {len(tests)} readable tests")
    twist = twist.model_copy(update={"tests": tests})
    shown = [e.input for e in twist.examples] + [t.input for t in twist.tests]
    try:
        cases = [parse_args(x, signature) for x in shown]
    except UnreadableError as e:
        return reject(f"unreadable input: {e}")
    # The original's own inputs are free extra checks (a rule twist can make one invalid, so errors there are ignored).
    extra = [t["args"] for t in variant.get("tricky_inputs") or [] if t.get("args")]

    stub = (variant.get("starter_code") or {}).get("python", "").replace(f"def {signature['name']}(", "def solve(")
    solver_user = (
        f"STATEMENT:\n{twist.statement}\n\nCONSTRAINTS:\n"
        + "\n".join(twist.constraints)
        # A neutral name: told to write "first_index_desc", a small model returned the first index even when
        # the new statement asked for the last one.
        + f"\n\nFUNCTION TO WRITE:\n{stub}"
    )
    solver = await llm.json(prompt("twist_solver.v1"), solver_user, SolverOut, "strong", temperature=0.0)
    if solver.confidence == "low":
        return reject("solver found the statement unclear")

    name = signature["name"]
    solutions = {
        "writer": with_name(python_source(twist.reference_solution), name),
        "solver": with_name(python_source(solver.solution), name),
    }
    against_original = twist.twist_kind == "story" or not allow_rules
    if against_original:
        solutions["original"] = variant["reference_solution"]
    outputs = {}
    for who, source in solutions.items():
        run = await runner.run("python", python_source(source), signature, cases + extra)
        if run is None:
            return None
        if run.compile_error:
            return reject(f"{who} solution doesn't compile: {run.compile_error}")
        outputs[who] = run.cases

    compare = variant.get("compare") or "exact"
    answers = []
    mismatches: list[dict[str, str]] = []
    for i, args in enumerate(cases + extra):
        got = {who: cs[i] for who, cs in outputs.items()}
        if i >= len(cases) and any(c.error for c in got.values()):
            continue
        first = got["writer"]
        if any(c.error or not same(c.value, first.value, compare) for c in got.values()):
            mismatches.append({"input": show(args), **{n: c.error or show(c.value) for n, c in got.items()}})
        answers.append(show(first.value))
    if mismatches:
        return reject(f"solutions disagree on {len(mismatches)} inputs", mismatches)

    claimed = [e.output for e in twist.examples] + [t.expected_output for t in twist.tests]
    wrong = [i for i, (c, a) in enumerate(zip(claimed, answers, strict=False)) if normalise(c) != normalise(a)]
    if wrong and not against_original:
        # Two solutions can share a misreading. With no verified solution to compare with, the writer's own
        # answers are the only other evidence, so they have to match too.
        return reject(f"{len(wrong)} of the writer's own answers differ from what the solutions return")

    fixed = twist.model_copy(deep=True)
    for example, answer in zip(fixed.examples, answers, strict=False):
        if normalise(example.output) != normalise(answer):
            example.explanation = None  # it explained a wrong answer
        example.output = answer
    for test, answer in zip(fixed.tests, answers[len(fixed.examples) :], strict=False):
        test.expected_output = answer
    return TwistOutcome(True, fixed, None, f"{len(solutions)} solutions agree on every input", [])


async def make_twist(
    llm: LLM, variant: dict[str, Any], runner: CodeRunner | None = None, allow_rules: bool = True
) -> TwistOutcome:
    writer_user = "Twist this verified problem.\n\nORIGINAL:\n" + _original(variant)
    signature = signature_of(variant)
    if signature is not None:
        params = ", ".join(p["name"] for p in signature["params"])
        writer_user += f"\n\nThe reference solution must define {signature['name']}({params})."
    if not allow_rules:
        writer_user += '\n\nMake a "story" twist only. The rule must stay exactly the same: same comparisons, same ties, same return value.'
    twist = await llm.json(prompt("twist_writer.v1"), writer_user, TwistOut, "strong", temperature=0.9)

    if runner is not None and runner.supports("python") and signature is not None:
        outcome = await _check_by_running(llm, runner, variant, signature, twist, allow_rules)
        if outcome is not None:
            return outcome

    if twist.twist_kind == "rule" and not allow_rules:
        return TwistOutcome(False, twist, None, "rule changes are switched off", [])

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
