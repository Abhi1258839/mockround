"""Turn a problem's examples and tricky inputs into runnable cases, and run a submission on them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.schemas import Trace
from app.services.code_runner import (
    CodeRunner,
    UnreadableError,
    parse_args,
    parse_value,
    python_source,
    same,
    show,
    signature_of,
)

MIN_CASES = 3


@dataclass
class Case:
    input: str
    args: dict[str, Any]
    expected: Any
    tricky: bool


@dataclass
class TestReport:
    __test__ = False  # not a pytest class

    compile_error: str | None
    traces: list[Trace]
    tricky: list[bool]  # which traces came from the hidden tricky inputs

    @property
    def passed(self) -> int:
        return sum(t.match for t in self.traces)

    @property
    def all_passed(self) -> bool:
        return self.compile_error is None and self.passed == len(self.traces)


def cases_of(problem: dict[str, Any], signature: dict[str, Any]) -> list[Case]:
    """Every readable example and tricky input, without repeats."""
    items = [(e, "output", False) for e in problem.get("examples") or []]
    items += [(t, "expected_output", True) for t in problem.get("tricky_inputs") or []]
    out: list[Case] = []
    for item, key, tricky in items:
        try:
            args = parse_args(item["input"], signature)
            expected = parse_value(item[key], signature["returns"])
        except UnreadableError:
            continue
        if all(c.args != args for c in out):
            out.append(Case(item["input"], args, expected, tricky))
    return out


async def trusted_cases(runner: CodeRunner, problem: dict[str, Any], signature: dict[str, Any]) -> list[Case]:
    """The cases whose expected answer the reference solution really gives. Problems twisted before the
    runner existed can hold wrong expected answers, and a student must not lose marks for those."""
    cases = cases_of(problem, signature)
    ref = await runner.run("python", python_source(problem["reference_solution"]), signature, [c.args for c in cases])
    if ref is None or ref.compile_error:
        return cases  # the reference can't be run (e.g. prose only): nothing to check against
    compare = problem.get("compare") or "exact"
    return [c for c, r in zip(cases, ref.cases, strict=True) if r.error is None and same(r.value, c.expected, compare)]


async def run_tests(runner: CodeRunner | None, problem: dict[str, Any], code: str, language: str) -> TestReport | None:
    """Real results for the submission, or None when it can't be run and the AI has to read it instead."""
    signature = signature_of(problem)
    if runner is None or signature is None or not runner.supports(language):
        return None
    cases = await trusted_cases(runner, problem, signature)
    if len(cases) < MIN_CASES:
        return None
    result = await runner.run(language, code, signature, [c.args for c in cases])
    if result is None:
        return None
    if result.compile_error is not None:
        return TestReport(result.compile_error, [], [])
    compare = problem.get("compare") or "exact"
    traces = [
        Trace(
            input=c.input,
            expected=show(c.expected),
            predicted=r.error if r.error is not None else show(r.value),
            match=r.error is None and same(r.value, c.expected, compare),
        )
        for c, r in zip(cases, result.cases, strict=True)
    ]
    return TestReport(None, traces, [c.tricky for c in cases])
