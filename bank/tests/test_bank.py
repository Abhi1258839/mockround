"""Bank tooling tests. The harness runs locally here (our own test code, not generated code)."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import BaseModel

import generate_variants as gv
from load import build_sql
from mrbank import sandbox
from mrbank.codegen import show_args, starter_code
from mrbank.files import load_base, load_candidates
from mrbank.schema import Signature, VariantCandidate, VerifiedVariant

SIG = Signature.model_validate({"name": "find_pair", "params": [{"name": "a", "type": "int[]"}, {"name": "max_gap", "type": "int"}], "returns": "int[]"})


def candidate(**over: Any) -> VariantCandidate:
    _, c = next((p, c) for p, c in load_candidates() if c.key == "two-sum--count-pairs")
    return c.model_copy(update=over)


def test_starter_code_all_languages() -> None:
    code = starter_code(SIG)
    assert code["cpp"].startswith("vector<int> findPair(vector<int>& a, int maxGap)")
    assert code["java"].startswith("int[] findPair(int[] a, int maxGap)")
    assert code["python"].startswith("def find_pair(a: list[int], max_gap: int) -> list[int]:")
    assert code["javascript"].startswith("function findPair(a, maxGap)")


def test_starter_code_linked_list_header() -> None:
    sig = Signature.model_validate({"name": "rev", "params": [{"name": "head", "type": "ListNode"}], "returns": "ListNode"})
    code = starter_code(sig)
    assert "struct ListNode" in code["cpp"] and "ListNode* rev(ListNode* head)" in code["cpp"]


def test_show_args() -> None:
    assert show_args(SIG, {"a": [1, 2], "max_gap": 3}) == "a = [1, 2], max_gap = 3"


def test_every_candidate_matches_a_base_problem() -> None:
    bases = load_base()
    for _, c in load_candidates():
        assert c.base_slug in bases
        assert c.signature.name and len(c.hints) == 3 and len(c.followups) == 4


def test_harness_passes_a_good_candidate() -> None:
    v = sandbox.run_local(sandbox.build_job(candidate(), seed=1, random_cases=50))
    assert v.ok, v.failures
    assert v.tricky_expected and v.example_outputs == [2, 3]


def test_harness_catches_wrong_reference() -> None:
    bad = candidate(reference_solution="def count_pairs(a, target):\n    return 0\n")
    v = sandbox.run_local(sandbox.build_job(bad, seed=1, random_cases=50))
    assert not v.ok and any("brute force" in f for f in v.failures)


def test_harness_catches_wrong_example_output() -> None:
    c = candidate()
    ex = c.examples[0].model_copy(update={"output": 99})
    v = sandbox.run_local(sandbox.build_job(c.model_copy(update={"examples": [ex, *c.examples[1:]]}), seed=1, random_cases=10))
    assert not v.ok and any("statement says 99" in f for f in v.failures)


def test_harness_catches_input_outside_constraints() -> None:
    c = candidate()
    t = c.tricky_inputs[0].model_copy(update={"args": {"a": [1], "target": 10**12}})
    v = sandbox.run_local(sandbox.build_job(c.model_copy(update={"tricky_inputs": [t, *c.tricky_inputs[1:]]}), seed=1, random_cases=10))
    assert not v.ok


def test_harness_catches_slow_reference() -> None:
    slow = candidate(reference_solution="def count_pairs(a, target):\n    n = len(a)\n    return sum(1 for i in range(n) for j in range(i + 1, n) if a[i] + a[j] == target)\n")
    job = sandbox.build_job(slow, seed=1, random_cases=10)
    job["case_seconds"] = 1
    v = sandbox.run_local(job)
    assert not v.ok and any("max-size" in f for f in v.failures)


def test_build_sql_is_idempotent_upsert() -> None:
    c = candidate()
    v = sandbox.run_local(sandbox.build_job(c, seed=1, random_cases=10))
    sql = build_sql(load_base(), [VerifiedVariant(candidate=c, verification=v, verified_at="2026-12-14T00:00:00Z")])
    assert "on conflict (variant_key) do update" in sql
    assert "add column if not exists variant_key" in sql
    assert "set verified = false" in sql and sql.strip().endswith("commit;")


class FakeLLM:
    """Returns the pilot candidate as if the model had written it."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, system: str, user: str, schema: type[BaseModel], effort: str) -> tuple[BaseModel, gv.Usage]:
        self.calls.append(schema.__name__)
        c = candidate()
        if schema is gv.BruteOut:
            return gv.BruteOut(brute_force=c.brute_force, ambiguities=[]), gv.Usage(input_tokens=100, output_tokens=50)
        w = gv.WriterOut(
            key="two-sum--fake", twist_summary=c.twist_summary, title=c.title, difficulty=c.difficulty, statement=c.statement,
            constraints=c.constraints, signature=c.signature, compare=c.compare,
            examples=[gv.ExampleOut(args_json=json.dumps(e.args), output_json=json.dumps(e.output), explanation="") for e in c.examples],
            approach=c.approach, reference_solution=c.reference_solution, input_generator=c.input_generator,
            input_validator=c.input_validator,
            tricky_inputs=[gv.TrickyOut(args_json=json.dumps(t.args), why_tricky=t.why_tricky) for t in c.tricky_inputs],
            optimal_time=c.optimal_time, optimal_space=c.optimal_space, hints=c.hints,
            followups=[gv.FollowupOut(**f.model_dump()) for f in c.followups],
        )  # fmt: skip
        return w, gv.Usage(input_tokens=1000, output_tokens=2000)


def test_generate_one_uses_two_separate_calls() -> None:
    llm = FakeLLM()
    logs: list[dict[str, Any]] = []
    base = load_base()["two-sum"]
    c = gv.generate_one(llm, "claude-opus-5-5", base, "output", [], logs.append)
    assert llm.calls == ["WriterOut", "BruteOut"]
    assert c.key == "two-sum--fake" and c.source == "llm"
    assert [r["call"] for r in logs] == ["writer", "brute"]
    assert logs[0]["cost_usd"] == pytest.approx((1000 * 4 + 2000 * 20) / 1e6)


def test_brute_prompt_never_shows_the_reference() -> None:
    llm = FakeLLM()
    w, _ = llm("", "", gv.WriterOut, "high")
    assert isinstance(w, gv.WriterOut)
    prompt = gv.brute_prompt(w)
    assert "seen = {}" not in prompt and w.statement in prompt


def test_dry_run_calls_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    llm = FakeLLM()
    assert gv.main(["--only", "two-sum", "--dry-run"], llm=llm) == 0
    assert llm.calls == [] and "about $" in capsys.readouterr().out
