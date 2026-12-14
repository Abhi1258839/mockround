from __future__ import annotations

from app.ai.judge_stub import placeholder_review
from app.schemas import EfficiencyPart, FundamentalsTopicResult, JudgeReview, RubricPart
from app.services import scoring


def review(c: float = 35, e: float = 20, ec: float = 7, q: float = 8, fully: bool = True) -> JudgeReview:
    return JudgeReview(
        traces=[],
        correctness=RubricPart(score=c, max=35, reason="correctness reason"),
        efficiency=EfficiencyPart(score=e, max=20, time="O(n)", space="O(n)", reason=""),
        edge_cases=RubricPart(score=ec, max=10, reason="edge reason"),
        code_quality=RubricPart(score=q, max=10, reason=""),
        bugs=[],
        followups=[],
        fully_correct=fully,
        confidence="high",
    )


def test_hint_penalty_is_5_each_capped_at_15() -> None:
    assert [scoring.hint_penalty(n) for n in (0, 2, 5)] == [0, 10, 15]


def test_problem_score_adds_parts_and_explanation_minus_hints() -> None:
    assert scoring.problem_score(review(), 25, 0) == 95
    assert scoring.problem_score(review(), 25, 3) == 80
    assert scoring.problem_score(review(0, 0, 0, 0), 0, 3) == 0


def test_explanation_score() -> None:
    assert scoring.explanation_score(False, 0) == 0
    assert scoring.explanation_score(True, 2) == 15
    assert scoring.explanation_score(True, 9) == 25


def test_cutoff_needs_average_and_one_fully_correct() -> None:
    r = scoring.round_one_result([60, 60], [True, False], 60)
    assert r.cleared and r.fully_correct_index == 0
    r = scoring.round_one_result([90, 90], [False, False], 60, [review(fully=False, c=20)] * 2)
    assert not r.cleared
    assert "fully correct" in r.reasons[0] and len(r.reasons) == 2
    assert not scoring.round_one_result([65, 70], [True, True], 70).cleared


def test_unsubmitted_problem_is_a_reason() -> None:
    r = scoring.round_one_result([80, 0], [True, False], 60, [review(), None])
    assert not r.cleared
    assert r.reasons[0] == "Problem 2 wasn't submitted."


def test_fundamentals_weighted_by_subject() -> None:
    results = [
        FundamentalsTopicResult(subject="DSA", topic="x", depth_reached=4),
        FundamentalsTopicResult(subject="OS", topic="y", depth_reached=2),
        FundamentalsTopicResult(subject="CN", topic="z", depth_reached=3, skipped=True),
    ]
    # Equal weights: (100 + 50 + 0) / 3
    assert scoring.fundamentals_score(results, {}) == 50
    # DSA 30, OS 20, CN 10: (3000 + 1000 + 0) / 60 = 66.7
    assert scoring.fundamentals_score(results, {"DSA": 30, "OS": 20, "CN": 10}) == 67
    assert scoring.fundamentals_score([], {}) == 0


def test_overall_weights_and_renormalises() -> None:
    assert scoring.overall_score({"coding": 70, "fundamentals": 64, "resume": 74}) == 69
    assert scoring.overall_score({"fundamentals": 60, "resume": 80}) == 68
    assert scoring.overall_score({}) == 0


def test_placeholder_judge_scores_empty_code_zero() -> None:
    variant = {"followups": [{"question": "q1"}], "optimal_time": "O(n)", "optimal_space": "O(1)"}
    starter = "def f(a):\n    pass\n"
    empty = placeholder_review(starter, starter, variant)
    assert scoring.code_only_score(empty) == 0 and not empty.fully_correct
    written = placeholder_review(starter + "    x = 1\n    y = 2\n    return x + y\n", starter, variant)
    assert written.placeholder and written.confidence == "low" and written.followups == ["q1"]
