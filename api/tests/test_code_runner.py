"""Running code for real: the sandbox, grading from results, and the twist check. The LLM is mocked.

The first tests need nothing. The rest need Node 22+ and `npm ci` in api/runner, and are skipped without it.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from app.ai.judge import EffPart, GroundedOut, JudgeOut, efficiency_score, judge_code
from app.ai.llm import LLMError
from app.ai.twist import SolverOut, TwistOut, make_twist
from app.config import Settings
from app.services.code_runner import (
    CodeRunner,
    UnreadableError,
    make_runner,
    parse_args,
    parse_value,
    python_source,
    same,
    signature_of,
)
from app.services.code_tests import run_tests
from tests.test_round1 import FakeLLM, judge_out

SIG = {
    "name": "first_index_desc",
    "params": [{"name": "a", "type": "int[]"}, {"name": "x", "type": "int"}],
    "returns": "int",
}
AT_OR_BELOW = "def first_index_desc(a, x):\n    for i, v in enumerate(a):\n        if v <= x:\n            return i\n    return -1\n"
EXACT = AT_OR_BELOW.replace("<=", "==")

# The problem from the bug report. The second example's answer is wrong: 75 <= 80, so it should be 1.
PROBLEM: dict[str, Any] = {
    "id": "v1",
    "title": "Decay schedule",
    "statement": "Return the first index i where a[i] hits or falls below x, or -1.",
    "examples": [
        {"input": "a = [90, 75, 75, 60, 10], x = 75", "output": "1"},
        {"input": "a = [90, 75, 60], x = 80", "output": "-1"},
    ],
    "constraints": "a is sorted in non-increasing order",
    "signature": SIG,
    "starter_code": {"python": "def first_index_desc(a: list[int], x: int) -> int:\n    pass\n"},
    "reference_solution": AT_OR_BELOW,
    "optimal_time": "O(log n)",
    "optimal_space": "O(1)",
    "tricky_inputs": [
        {"input": "a = [], x = 1", "expected_output": "-1", "why_tricky": "empty"},
        {"input": "a = [5, 5, 5], x = 5", "expected_output": "0", "why_tricky": "all equal"},
        {"input": "a = [9, 7, 5], x = 10", "expected_output": "0", "why_tricky": "all below"},
        {"input": "a = [5, 3], x = 4", "expected_output": "1", "why_tricky": "last"},
        {"input": "a = [3, 0, 0, -3], x = 0", "expected_output": "1", "why_tricky": "duplicates"},
    ],
    "followups": [],
    "hints": ["1", "2", "3"],
}
CPP = """int firstIndexDesc(vector<int>& a, int x) {
    int low = 0;
    int high = a.size() - 1;
    int ans = -1;
    while (low <= high) {
        int mid = low + (high - low) / 2;
        if (a[mid] <= x) {
            ans = mid;
            high = mid - 1;
        }
        else {
            low = mid + 1;
        }
    }
    return ans;
}
"""


def opinion(**over: Any) -> dict[str, Any]:
    """An AI that is wrong about everything it can be wrong about."""
    return {
        "diagnosis": "Finds the LAST index, not the first.",
        "bugs": [{"line": 8, "description": "inverted logic"}],
        "efficiency": {"score": 20, "time": "O(log n)", "space": "O(1)", "reason": "Optimal."},
        "code_quality": {"score": 9, "reason": "Clear names."},
        "followup_questions": ["q1", "q2", "q3", "q4"],
        **over,
    }


def test_parse_and_compare() -> None:
    assert parse_args("a = [1, 2], x = -3", SIG) == {"a": [1, 2], "x": -3}
    assert parse_value("True", "bool") is True and parse_value("true", "bool") is True
    assert parse_value("(1, 2)", "int[]") == [1, 2] and parse_value("'ab'", "string") == "ab"
    for bad, t in (("[1, 'b']", "int[]"), ("oops", "int"), ("99999999999", "int"), ("True", "int")):
        with pytest.raises(UnreadableError):
            parse_value(bad, t)
    with pytest.raises(UnreadableError):
        parse_args("a = [1]", SIG)
    assert same(2.0, 2) and not same(2.5, 2) and not same([1], [1, 2]) and not same(None, -1)
    assert same([2, 1], [1, 2], "unordered") and not same([2, 1], [1, 2])
    assert python_source("Approach: x\n\nPython reference:\ndef f(): ...").strip() == "def f(): ..."


def test_signature_from_starter_code() -> None:
    starter = {
        "cpp": "vector<int> findPair(vector<vector<int>>& a, long long target, string s) {\n    \n}\n",
        "python": "def find_pair(a: list[list[int]], target: int, s: str) -> list[int]:\n    pass\n",
    }
    sig = signature_of({"starter_code": starter})
    assert sig and sig["name"] == "find_pair" and sig["returns"] == "int[]"
    assert [(p["name"], p["type"]) for p in sig["params"]] == [("a", "int[][]"), ("target", "long"), ("s", "string")]
    assert signature_of({"starter_code": {}}) is None


def test_efficiency_follows_the_rubric_not_the_ais_number() -> None:
    def score(time: str, space: str = "O(1)") -> float:
        return efficiency_score(EffPart(score=7, reason="", time=time, space=space), PROBLEM)

    assert score("O(log n)") == 20 and score("O(log n)", "O(n)") == 15
    assert score("O(n)") == 12 and score("O(n^2)") == 5
    assert score("depends") == 7 and score("O(1)") == 7  # unknown, or better than possible: the AI's number


async def test_failing_hand_trace_gets_a_second_look() -> None:
    llm = FakeLLM({JudgeOut: [judge_out(score=5, fully=False, match=False), judge_out()]})
    r = await judge_code(llm, PROBLEM, CPP, "java", "")
    assert len(llm.calls) == 2 and r.confidence == "low" and not r.executed


@pytest.fixture(scope="module")
def runner() -> CodeRunner:
    r = make_runner(Settings(code_case_ms=1000))
    if r is None:
        pytest.skip("needs Node 22+ and `npm ci` in api/runner")
    return r


async def test_correct_code_gets_full_marks_whatever_the_ai_thinks(runner: CodeRunner) -> None:
    r = await judge_code(FakeLLM({GroundedOut: opinion()}), PROBLEM, CPP, "cpp", "", runner)
    assert r.executed and r.fully_correct and r.confidence == "high"
    assert r.correctness.score == 35 and r.edge_cases.score == 10
    assert r.bugs == [] and "LAST" not in r.correctness.reason
    # The example with the wrong expected answer isn't held against the student.
    assert len(r.traces) == 6 and all(t.input != "a = [90, 75, 60], x = 80" for t in r.traces)


async def test_wrong_code_fails_with_the_real_output(runner: CodeRunner) -> None:
    last = CPP.replace("high = mid - 1", "low = mid + 1")  # really does find the last index
    r = await judge_code(FakeLLM({GroundedOut: opinion()}), PROBLEM, last, "cpp", "", runner)
    assert not r.fully_correct and r.correctness.score < 30 and r.bugs
    assert next(t for t in r.traces if t.input == "a = [5, 5, 5], x = 5").predicted == "2"


async def test_compile_error(runner: CodeRunner) -> None:
    typo = CPP.replace("int low", "nt low")
    r = await judge_code(FakeLLM({GroundedOut: opinion()}), PROBLEM, typo, "cpp", "", runner)
    assert (
        not r.fully_correct and r.correctness.score == 10 and "line 2: unknown type name 'nt'" in r.correctness.reason
    )


@pytest.mark.parametrize(
    ("language", "code"),
    [
        ("python", AT_OR_BELOW),
        ("python", "class Solution:\n    def first_index_desc(self, a: List[int], x: int) -> int:\n        return next((i for i, v in enumerate(a) if v <= x), -1)"),
        ("javascript", "const firstIndexDesc = (a, x) => a.findIndex((v) => v <= x);"),
        ("cpp", "#include <vector>\n#define int long long\nclass Solution { public: int firstIndexDesc(vector<int>& a, int x) { for (long i = 0; i < (long)a.size(); i++) if (a[i] <= x) return max(i, 0L); return -1; } };\nsigned main() { return 0; }"),
    ],
)  # fmt: skip
async def test_languages_and_styles(runner: CodeRunner, language: str, code: str) -> None:
    report = await run_tests(runner, PROBLEM, code, language)
    assert report and report.all_passed, report


async def test_loops_and_crashes_are_contained(runner: CodeRunner) -> None:
    cases = [{"a": [1], "x": 1}, {"a": [], "x": 1}, {"a": [7], "x": 7}]
    loop = "def first_index_desc(a, x):\n    while a == [1]: pass\n    return a[0]"
    r = await runner.run("python", loop, SIG, cases)
    assert r and r.cases[0].error == "took too long" and "IndexError" in (r.cases[1].error or "")
    assert r.cases[2].value == 7


async def test_no_files_no_network_no_secrets(runner: CodeRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "top-secret")
    sig = {"name": "f", "params": [{"name": "n", "type": "int"}], "returns": "string"}
    py = """
import os
def f(n):
    out = []
    for path in ("/etc/passwd", "../../../../etc/passwd", "/home", "/proc/self/environ"):
        try:
            os.stat(path); out.append(path)
        except OSError: pass
    try:
        import socket; socket.create_connection(("1.1.1.1", 53), 1); out.append("network")
    except Exception: pass
    try:
        os.system("true"); out.append("shell")
    except Exception: pass
    return ",".join(out + list(os.environ))
"""
    r = await runner.run("python", py, sig, [{"n": 1}])
    assert r and r.cases[0].error is None and r.cases[0].value == ""
    js = "function f(n) { return [typeof process, typeof require, typeof fetch].join() }"
    r = await runner.run("javascript", js, sig, [{"n": 1}])
    assert r and r.cases[0].value == "undefined,undefined,undefined"


def twist(reference: str, kind: str = "rule") -> dict[str, Any]:
    return {
        "twist_kind": kind,
        "twist_summary": "at or below",
        "title": "Decay schedule",
        "statement": PROBLEM["statement"],
        "examples": [{**PROBLEM["examples"][0]}, {**PROBLEM["examples"][1], "explanation": "No match."}],
        "constraints": ["sorted"],
        "reference_solution": reference,
        "tests": PROBLEM["tricky_inputs"],
        "hints": ["1", "2", "3"],
        "followups": [{"question": "a"}, {"question": "b"}],
        "optimal_time": "O(log n)",
        "optimal_space": "O(1)",
    }


VARIANT = {**PROBLEM, "examples": [], "tricky_inputs": [], "reference_solution": EXACT}


async def test_twist_answers_come_from_running_it(runner: CodeRunner) -> None:
    original = {**VARIANT, "reference_solution": AT_OR_BELOW}
    llm = FakeLLM({TwistOut: twist(AT_OR_BELOW, "story"), SolverOut: {"solution": AT_OR_BELOW, "confidence": "high"}})
    out = await make_twist(llm, original, runner)
    assert out.passed and out.twist
    assert out.twist.examples[1].output == "1" and out.twist.examples[1].explanation is None  # was -1


async def test_twist_rejected_when_statement_and_solution_disagree(runner: CodeRunner) -> None:
    # The likely cause of the reported problem: a new statement on top of the original's solution.
    llm = FakeLLM({TwistOut: twist(EXACT), SolverOut: {"solution": AT_OR_BELOW, "confidence": "high"}})
    out = await make_twist(llm, VARIANT, runner)
    assert not out.passed and out.mismatches
    # "Only the story changed" is checked against the verified original.
    llm = FakeLLM({TwistOut: twist(AT_OR_BELOW, "story"), SolverOut: {"solution": AT_OR_BELOW, "confidence": "high"}})
    assert not (await make_twist(llm, VARIANT, runner)).passed


async def test_submit_runs_the_code_end_to_end(app_client: Any, new_user: Any, runner: CodeRunner) -> None:
    client, _ = app_client
    app = client._transport.app
    # Every twist fails here, so the verified problem is served (its signature is read from the starter code).
    app.state.llm = FakeLLM({TwistOut: lambda u: LLMError("no twist"), GroundedOut: lambda u: opinion()})
    app.state.runner = runner
    try:
        _, headers = await new_user()
        r = await client.post("/sessions", json={"role": "sde-intern", "rounds": ["coding"]}, headers=headers)
        sid = r.json()["id"]
        for _ in range(100):
            s = (await client.get(f"/sessions/{sid}", headers=headers)).json()
            if not any(p["preparing"] for p in s["coding"]["problems"]):
                break
            await asyncio.sleep(0.02)
        code = s["coding"]["problems"][0]["problem"]["starterCode"]["python"].replace("pass", 'return "wrong"')
        body = {"problemIndex": 0, "language": "python", "code": code}
        review = (await client.post(f"/sessions/{sid}/submit", json=body, headers=headers)).json()
        assert review["executed"] and not review["fullyCorrect"] and review["correctness"]["score"] == 0
        assert review["traces"][0]["predicted"] == '"wrong"'
    finally:
        app.state.llm = app.state.runner = None


async def test_small_model_slips_dont_lose_the_problem(runner: CodeRunner) -> None:
    # Seen on qwen3.5:4b: four hints instead of three, and a renamed function.
    slips = twist(AT_OR_BELOW.replace("first_index_desc", "find_decay_step"))
    slips["hints"] = ["1", "2", "3", "4"]
    slips["examples"] = slips["examples"][:1]
    slips["tests"] = [*slips["tests"], {"input": "a = sorted list, x = 3", "expected_output": "1"}]
    llm = FakeLLM({TwistOut: slips, SolverOut: {"solution": AT_OR_BELOW, "confidence": "high"}})
    out = await make_twist(llm, VARIANT, runner)
    assert out.passed and out.twist and out.twist.hints == ["1", "2", "3"] and len(out.twist.tests) == 5


async def test_two_solutions_sharing_a_mistake(runner: CodeRunner) -> None:
    # Seen on qwen3.5:4b: the statement asked for the last index, both solutions returned the first.
    shared = twist(EXACT)
    shared["statement"] = "Return the last index where x appears, or -1."
    shared["examples"] = [{"input": "a = [90, 75, 75, 60, 10], x = 75", "output": "2"}]
    seen: list[str] = []

    def solver(user: str) -> dict[str, Any]:
        seen.append(user)
        return {"solution": EXACT.replace("first_index_desc", "solve"), "confidence": "high"}

    out = await make_twist(FakeLLM({TwistOut: shared, SolverOut: solver}), VARIANT, runner)
    assert not out.passed and "writer's own answers" in out.reason
    assert "def solve(" in seen[0] and "first_index" not in seen[0]  # the old name must not hint at the old rule


async def test_without_rule_changes_the_original_solution_always_decides(runner: CodeRunner) -> None:
    llm = FakeLLM({TwistOut: twist(AT_OR_BELOW), SolverOut: {"solution": AT_OR_BELOW, "confidence": "high"}})
    out = await make_twist(llm, VARIANT, runner, allow_rules=False)  # called a "rule" twist, original is ==
    assert not out.passed and "disagree" in out.reason
