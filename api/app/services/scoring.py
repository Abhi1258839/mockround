"""Scoring rules from CLAUDE.md 8.4, 9 and 11. Pure functions, unit tested.

Ported from web/lib/interview/scoring.ts (Phase 1). The browser no longer scores anything.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.schemas import FundamentalsTopicResult, JudgeReview, RoundOneResult

HINT_PENALTY = 5
MAX_HINT_PENALTY = 15
MAX_HINTS = 3
EXPLANATION_MAX = 25
FOLLOWUPS_PER_PROBLEM = 4
ROUND_WEIGHTS: dict[str, float] = {"coding": 0.5, "fundamentals": 0.3, "resume": 0.2}


def explanation_score(approach_given: bool, followups_answered: int) -> int:
    """Phase 2 stand-in for the judge's explanation score: 5 for explaining the approach,
    5 per follow-up answered. Phase 4 replaces this with the judge scoring the answers."""
    answered = max(0, min(FOLLOWUPS_PER_PROBLEM, followups_answered))
    return min(EXPLANATION_MAX, (5 if approach_given else 0) + answered * 5)


def hint_penalty(hints_used: int) -> int:
    return min(MAX_HINT_PENALTY, max(0, hints_used) * HINT_PENALTY)


def code_only_score(review: JudgeReview) -> float:
    return review.correctness.score + review.efficiency.score + review.edge_cases.score + review.code_quality.score


def problem_score(review: JudgeReview, explanation: float, hints_used: int) -> float:
    raw = code_only_score(review) + explanation - hint_penalty(hints_used)
    return max(0.0, min(100.0, raw))


def round_one_result(
    scores: Sequence[float],
    fully_correct: Sequence[bool],
    cutoff: int,
    reviews: Sequence[JudgeReview | None] = (),
    hints_used: Sequence[int] = (),
) -> RoundOneResult:
    """Cutoff rule: average >= cutoff AND at least one problem fully correct."""
    average = sum(scores) / len(scores) if scores else 0.0
    idx = next((i for i, ok in enumerate(fully_correct) if ok), None)
    cleared = average >= cutoff and idx is not None
    return RoundOneResult(
        scores=list(scores),
        average=round(average, 1),
        cutoff=cutoff,
        any_fully_correct=idx is not None,
        fully_correct_index=idx,
        cleared=cleared,
        reasons=[] if cleared else _biggest_reasons(average, cutoff, idx is not None, reviews, hints_used),
    )


def _biggest_reasons(
    average: float,
    cutoff: int,
    any_fully_correct: bool,
    reviews: Sequence[JudgeReview | None],
    hints_used: Sequence[int],
) -> list[str]:
    out: list[tuple[float, str]] = []
    if not any_fully_correct:
        out.append((100, "Neither solution was fully correct on the tricky inputs."))
    for i, r in enumerate(reviews):
        if r is None:
            out.append((99, f"Problem {i + 1} wasn't submitted."))
            continue
        out.append((r.correctness.max - r.correctness.score, f"Problem {i + 1}: {r.correctness.reason}"))
        out.append((r.edge_cases.max - r.edge_cases.score, f"Problem {i + 1}: {r.edge_cases.reason}"))
    hints = sum(hints_used)
    if hints > 0:
        out.append((hint_penalty(hints), f"{hints} hint{'s' if hints > 1 else ''} used (−{HINT_PENALTY} each)."))
    if average < cutoff and not out:
        out.append((cutoff - average, f"Average below the cutoff of {cutoff}."))
    out = [r for r in out if r[0] > 0]
    out.sort(key=lambda r: -r[0])
    return [text for _, text in out[:2]]


def topic_score(result: FundamentalsTopicResult) -> float:
    """Phase 5: the judged topic score (answers scored 0-10, weighted by depth). Older results: depth reached."""
    if result.score is not None:
        return result.score
    return 0.0 if result.skipped else result.depth_reached / 4 * 100


def fundamentals_score(results: Sequence[FundamentalsTopicResult], weights: Mapping[str, float]) -> int:
    """Round 2 = average of subject scores, weighted by the role's subject weights (CLAUDE.md 9). A
    subject with more than one topic counts once, with the average of its topics.
    Weights are renormalised over the subjects actually covered."""
    by_subject: dict[str, list[float]] = {}
    for r in results:
        by_subject.setdefault(r.subject, []).append(topic_score(r))
    total_w = sum(weights.get(s, 1.0) for s in by_subject)
    if not total_w:
        return 0
    return round(sum(sum(t) / len(t) * weights.get(s, 1.0) for s, t in by_subject.items()) / total_w)


def resume_score(answered: int) -> int:
    """Phase 2 stand-in for the resume judge (Phase 5): more ladder steps answered, higher score."""
    return min(100, round(40 + max(0, answered) * 4.5))


def overall_score(per_round: Mapping[str, float]) -> int:
    """Weighted average over the rounds actually taken (weights renormalised)."""
    kinds = [k for k in per_round if k in ROUND_WEIGHTS]
    total_w = sum(ROUND_WEIGHTS[k] for k in kinds)
    if not total_w:
        return 0
    return round(sum(per_round[k] * ROUND_WEIGHTS[k] for k in kinds) / total_w)


def verdict(overall: float, role_label: str, difficulty: str) -> str:
    level = "top product company" if difficulty == "top" else "standard"
    if overall >= 75:
        return f"Strong: likely to clear a {level} {role_label} loop"
    if overall >= 60:
        return f"Likely to clear a {level} {role_label} loop"
    if overall >= 45:
        return f"Borderline for a {level} {role_label} loop"
    return f"Not ready yet for a {level} {role_label} loop"
