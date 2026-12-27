"""Live skill estimate for the depth ladder (CLAUDE.md 9). Pure maths, no LLM, unit tested.

Skill is one number: how many of the 4 levels of a topic the student masters (about 0 to 4). We keep
a belief over it (a grid of probabilities), start it from what we already know (past interviews, the
topics finished in this one) and update it with every judged answer. It decides where the next topic
opens: a student who will almost certainly pass the definition question starts one level deeper, which
leaves time for the questions that tell us something. (Also skipping levels in the middle of a topic
was tried in evals/interviewer_sim.py and made no difference, so it isn't here.)

The estimate only chooses questions. It never adds or removes marks: a level is scored from an
answer to that level or a deeper one (see ``credited``).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

LEVELS = 4
GOOD_SCORE = 6.0  # 0-10; at or above this a level counts as passed
GRID = [i / 10 - 1 for i in range(61)]  # -1.0 .. 5.0
SLOPE = 2.0
SKIP_CONFIDENCE = 0.9  # open at level 2 when level 1 is this likely to be passed

Scores = Sequence[float | None]


@dataclass(frozen=True)
class Belief:
    mean: float
    sd: float


DEFAULT = Belief(2.0, 1.2)


def p_pass(skill: float, level: int) -> float:
    """Chance of passing ``level`` (1-4) at this skill."""
    return 1 / (1 + math.exp(-SLOPE * (skill - (level - 0.5))))


def prior(
    history: tuple[float, int] | None = None, finished: Sequence[Belief] = (), default: Belief = DEFAULT
) -> Belief:
    """Starting belief for a topic: a precision-weighted mix of the average student, this topic's past
    average score (0-100, attempts) and how the student did on the other topics of this interview."""
    parts = [default]
    if history is not None and history[1] > 0:
        avg, attempts = history
        parts.append(Belief(avg / 100 * LEVELS, math.sqrt(0.6**2 + 1.0 / min(attempts, 3))))
    if finished:
        mean = sum(b.mean for b in finished) / len(finished)
        parts.append(Belief(mean, math.sqrt(0.8**2 + 0.8**2 / len(finished))))
    weights = [1 / b.sd**2 for b in parts]
    total = sum(weights)
    return Belief(sum(w * b.mean for w, b in zip(weights, parts, strict=True)) / total, math.sqrt(1 / total))


def _posterior(start: Belief, scores: Scores) -> list[float]:
    probs = []
    for x in GRID:
        logp = -((x - start.mean) ** 2) / (2 * start.sd**2)
        for i, s in enumerate(scores):
            if s is None:
                continue
            y = max(0.0, min(1.0, (s - 2) / 8))  # 6/10, the pass line, is neutral evidence
            p = p_pass(x, i + 1)
            logp += y * math.log(p) + (1 - y) * math.log(1 - p)
        probs.append(logp)
    top = max(probs)
    raw = [math.exp(v - top) for v in probs]
    total = sum(raw)
    return [r / total for r in raw]


def _summary(probs: Sequence[float]) -> Belief:
    mean = sum(p * x for p, x in zip(probs, GRID, strict=True))
    return Belief(mean, math.sqrt(sum(p * (x - mean) ** 2 for p, x in zip(probs, GRID, strict=True))))


def estimate(start: Belief, scores: Scores) -> Belief:
    return _summary(_posterior(start, scores))


def chance(start: Belief, scores: Scores, level: int) -> float:
    """Predicted chance that the student passes ``level`` next, averaged over the belief."""
    return sum(p * p_pass(x, level) for p, x in zip(_posterior(start, scores), GRID, strict=True))


# ---------------------------------------------------------------- the ladder


def first_level(start: Belief, warm_up: bool) -> int:
    """1, or 2 when the student has clearly shown they don't need the definition question."""
    return 1 if warm_up or chance(start, [], 1) < SKIP_CONFIDENCE else 2


@dataclass(frozen=True)
class Move:
    kind: Literal["ask", "nudge", "done"]
    level: int
    reason: str


def next_move(scores: Scores, level: int, nudged: bool, overtime: bool) -> Move:
    """What to do after the answer on ``level`` was judged (its score is already in ``scores``)."""
    score = scores[level - 1]
    assert score is not None
    if score < GOOD_SCORE:
        if not nudged and not overtime:
            return Move("nudge", level, "weak answer, one more chance on the same level")
        skipped = [i for i in range(1, level) if scores[i - 1] is None]
        if skipped:  # never leave a skipped level unasked after a miss, even if the topic is running long
            return Move("ask", skipped[-1], "missed the harder level, so go back to the one that was skipped")
        return Move("done", level, "found the level where the answers stop")
    if any(s is not None for s in scores[level:]):
        return Move("done", level, "a deeper level was already tried")
    if level == LEVELS:
        return Move("done", level, "passed the deepest level")
    if overtime:
        return Move("done", level, "topic time is up")
    return Move("ask", level + 1, "good answer, one level deeper")


def credited(scores: Scores) -> list[float | None]:
    """Fill a level that was skipped with the best score at a deeper level that was asked. Levels
    beyond the deepest question stay None (they count 0)."""
    out = list(scores)
    best: float | None = None
    for i in range(len(out) - 1, -1, -1):
        s = out[i]
        if s is None:
            out[i] = best
        else:
            best = s if best is None else max(best, s)
    return out


# ---------------------------------------------------------------- time


def topic_seconds(limit: float, left_at_start: float, topics_to_go: int) -> float:
    """Time budget for a topic: the usual limit, or an equal share of what's left if that is less, so
    a slow topic doesn't push a whole subject off the end of the round."""
    return min(limit, left_at_start / max(1, topics_to_go))


def best_extra_subject(weights: dict[str, float], done: dict[str, list[float]], open_subjects: set[str]) -> str | None:
    """Where one more topic makes the round score most reliable.

    The round score is a weighted sum of subject averages, so a further topic in a subject with n
    topics cuts its variance by weight^2 * spread / (n * (n + 1)). Mid-range subjects vary more from
    topic to topic than ones answered fully or not at all."""

    def gain(s: str) -> float:
        got = done.get(s, [])
        if not got:
            return math.inf
        m = sum(got) / len(got) / 100
        n = len(got)
        return weights[s] ** 2 * (m * (1 - m) + 0.1) / (n * (n + 1))

    options = [s for s in weights if s in open_subjects and weights[s] > 0]
    return max(options, key=lambda s: (gain(s), weights[s])) if options else None
