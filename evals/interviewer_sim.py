"""Does the adaptive Round 2 ladder measure students better than the old fixed one?

Simulated students (no LLM, no cost) sit a 15-minute SDE-intern round under both rules. The answer
model here is deliberately not the one skill.py assumes (different slope, noisy scores), and judge
noise can be raised to imitate a small local model. The true score is what the student would get on
average over every topic in the content files with a perfect judge.

    cd api && uv run python ../evals/interviewer_sim.py [students]
"""

from __future__ import annotations

import math
import random
import statistics as st
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.content import Content, load_content  # noqa: E402
from app.schemas import FundamentalsTopicResult  # noqa: E402
from app.services import round2, scoring, skill  # noqa: E402

ROLE, MINUTES, TOPIC_SECONDS = "sde-intern", 15, 180


@dataclass
class Student:
    rng: random.Random
    noise: float
    general: float = 0.0
    skills: dict[tuple[str, str], float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.general = self.rng.uniform(0.3, 3.9)

    def setup(self, content: Content) -> None:
        for s in content.role(ROLE).subjects:  # type: ignore[union-attr]
            level = self.general + self.rng.gauss(0, 0.6)
            for t in content.topics[s]:
                self.skills[(s, t.topic)] = level + self.rng.gauss(0, 0.6)

    def expected(self, key: tuple[str, str], level: int) -> float:
        return 10 / (1 + math.exp(-1.4 * (self.skills[key] - (level - 0.7))))

    def answer(self, key: tuple[str, str], level: int, nudged: bool) -> float:
        s = self.expected(key, level) + (1.0 if nudged else 0.0) + self.rng.gauss(0, self.noise)
        s = float(max(0, min(10, round(s))))
        return min(s, round2.NUDGED_CAP) if nudged else s


def true_score(content: Content, stu: Student) -> float:
    role = content.role(ROLE)
    assert role is not None
    total = 0.0
    for s, w in role.subjects.items():
        per_topic = []
        for t in content.topics[s]:
            ls: list[float | None] = [None] * 4
            for lv in range(1, 5):
                ls[lv - 1] = stu.expected((s, t.topic), lv)
                if ls[lv - 1] < 6:  # type: ignore[operator]
                    break
            per_topic.append(round2.topic_score(ls))
        total += w * st.mean(per_topic)
    return total / sum(role.subjects.values())


def interview(content: Content, stu: Student, adaptive: bool, extras: bool) -> tuple[float, int, int, int]:
    """(round score, questions asked, topics finished, subjects covered)"""
    rng = stu.rng
    plan = round2.pick_topics(content, ROLE, {}, set(), rng)
    d: dict[str, list] = {"plan": plan, "results": []}  # type: ignore[type-arg]
    beliefs: list[skill.Belief] = []
    left, asked, i = MINUTES * 60.0, 0, 0
    while i < len(plan):
        key = (plan[i]["subject"], plan[i]["topic"])
        start = skill.prior(None, beliefs)
        scores: list[float | None] = [None] * 4
        level = skill.first_level(start, i == 0) if adaptive else 1
        nudged, spent, out_of_time = False, 0.0, False
        while True:
            secs = rng.uniform(25, 45) if nudged else rng.uniform(40, 75)
            if secs > left:
                out_of_time = True
                break
            left, spent, asked = left - secs, spent + secs, asked + 1
            got = stu.answer(key, level, nudged)
            scores[level - 1] = max(got, scores[level - 1] or 0.0)
            budget = skill.topic_seconds(TOPIC_SECONDS, left + spent, len(plan) - i) if adaptive else TOPIC_SECONDS
            over = spent > budget
            if adaptive:
                m = skill.next_move(scores, level, nudged, over)
            elif got >= 6:
                m = skill.Move("done" if over or level == 4 else "ask", level + 1, "")
            else:
                m = skill.Move("done" if nudged or over else "nudge", level, "")
            if m.kind == "done":
                break
            nudged = m.kind == "nudge"
            level = m.level
        if any(s is not None for s in scores):
            beliefs.append(skill.estimate(start, scores))
            final = skill.credited(scores) if adaptive else scores
            d["results"].append(
                {"subject": key[0], "topic": key[1], "score": round2.topic_score(final), "depth_reached": 0}
            )
        if out_of_time or left <= 30:
            break
        i += 1
        if adaptive and extras and i >= len(plan) and left > round2.EXTRA_TOPIC_SECONDS:
            more = round2.pick_extra(content, ROLE, d, {}, set(), rng)
            if more:
                plan.append(more)
    results = [FundamentalsTopicResult.model_validate(r) for r in d["results"]]
    role = content.role(ROLE)
    assert role is not None
    return scoring.fundamentals_score(results, role.subjects), asked, len(results), len({r.subject for r in results})


def run(n: int, noise: float) -> None:
    content = load_content(ROOT / "content")
    rules = {"old ladder": (False, False), "adaptive": (True, True)}
    print(f"\n{n} students, judge noise sd {noise}/10")
    print(f"{'rule':<12}{'avg error':>10}{'bias':>7}{'corr':>7}{'questions':>11}{'topics':>8}{'5 subjects':>12}")
    for name, (adaptive, extras) in rules.items():
        truth, got, q, t, full = [], [], [], [], []
        for i in range(n):
            stu = Student(random.Random(i), noise)
            stu.setup(content)
            truth.append(true_score(content, stu))
            score, asked, topics, subjects = interview(content, stu, adaptive, extras)
            got.append(score)
            q.append(asked)
            t.append(topics)
            full.append(subjects == 5)
        err = [abs(a - b) for a, b in zip(got, truth, strict=True)]
        bias = st.mean(a - b for a, b in zip(got, truth, strict=True))
        print(
            f"{name:<12}{st.mean(err):>10.1f}{bias:>7.1f}{st.correlation(got, truth):>7.3f}"
            f"{st.mean(q):>11.1f}{st.mean(t):>8.1f}{100 * st.mean(full):>11.0f}%"
        )
        thirds = sorted(range(n), key=lambda k: truth[k])
        parts = [thirds[: n // 3], thirds[n // 3 : 2 * n // 3], thirds[2 * n // 3 :]]
        print(
            "            avg error weak/middle/strong: "
            + " / ".join(f"{st.mean(err[k] for k in p):.1f}" for p in parts)
        )


if __name__ == "__main__":
    size = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    for noise in (1.0, 2.0):
        run(size, noise)
