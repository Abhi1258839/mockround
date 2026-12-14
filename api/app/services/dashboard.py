"""Home, Progress and Practice data (CLAUDE.md 3.1, 3.8, 3.9 and 11)."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from app.config import Settings
from app.content import Content
from app.db.pool import Database
from app.schemas import (
    BatchInsight,
    FromTo,
    HomeUser,
    HomeView,
    InterviewSummary,
    PatternProgress,
    ProgressView,
    Readiness,
    SubjectProgress,
    WeakSpot,
)

AREAS = [("coding", "Coding"), ("fundamentals", "Fundamentals"), ("resume", "Resume")]
DEFAULT_ROLE = "sde-intern"


def _avg(values: list[float]) -> int | None:
    return round(sum(values) / len(values)) if values else None


def readiness(cards: list[dict[str, Any]]) -> Readiness | None:
    """Average of the last 3 completed interviews, per area. ``cards`` are newest first."""
    if not cards:
        return None
    last3 = cards[:3]
    per: dict[str, int | None] = {}
    for key, _ in AREAS:
        per[key] = _avg([float(c["per_round"][key]["score"]) for c in last3 if key in (c["per_round"] or {})])
    overall = _avg([float(c["overall"]) for c in last3]) or 0
    trend = None
    prev = cards[3:6]
    if prev:
        delta = overall - (_avg([float(c["overall"]) for c in prev]) or 0)
        n = len(last3)
        if delta > 0:
            trend = f"Up {delta} points in your last {n} mocks"
        elif delta < 0:
            trend = f"Down {-delta} points in your last {n} mocks"
        else:
            trend = f"Steady over your last {n} mocks"
    return Readiness(
        overall=overall, coding=per["coding"], fundamentals=per["fundamentals"], resume=per["resume"], trend=trend
    )


async def _cards(conn: Any, user_id: UUID) -> list[dict[str, Any]]:
    rows = await conn.fetch(
        "select s.id, s.role, s.started_at, c.overall, c.per_round from public.scorecards c "
        "join public.interview_sessions s on s.id = c.session_id "
        "where s.user_id = $1 and s.status = 'completed' order by s.started_at desc",
        user_id,
    )
    return [dict(r) for r in rows]


async def home(db: Database, settings: Settings, content: Content, user_id: UUID, name: str | None) -> HomeView:
    async with db.as_user(user_id) as conn:
        profile_name = await conn.fetchval("select name from public.profiles where id = $1", user_id)
        cards = await _cards(conn, user_id)
        weak = await conn.fetch(
            "select subject, topic, avg_score from public.topic_scores where user_id = $1 "
            "order by avg_score asc limit 3",
            user_id,
        )
        last_role = await conn.fetchval(
            "select role from public.interview_sessions where user_id = $1 order by started_at desc limit 1", user_id
        )
        role_id = last_role if last_role and content.role(last_role) else DEFAULT_ROLE
        stats = await conn.fetchrow("select * from public.batch_stats($1)", role_id)

    display = (profile_name or name or "there").split(" ")[0]
    most_missed = None
    if stats and stats["most_missed_subject"]:
        topic = content.find_topic(stats["most_missed_subject"], stats["most_missed_topic"])
        most_missed = (
            topic.levels[2].question
            if topic and len(topic.levels) > 2
            else (f"{stats['most_missed_subject']}: {stats['most_missed_topic']}")
        )
    season = None
    if settings.placement_season_start:
        season = max(0, (settings.placement_season_start - date.today()).days)
    role = content.roles[role_id]
    return HomeView(
        user=HomeUser(name=display, initial=display[:1].upper()),
        placement_season_in_days=season,
        readiness=readiness(cards),
        weak_spots=[
            WeakSpot(label=f"{w['subject']}: {w['topic']}", percent=round(float(w["avg_score"])), href="/practice")
            for w in weak
        ],
        recent=[
            InterviewSummary(
                id=c["id"],
                date=c["started_at"].strftime("%d %b"),
                role=content.roles[c["role"]].label if c["role"] in content.roles else c["role"],
                score=round(float(c["overall"])),
                passed=bool((c["per_round"] or {}).get("coding", {}).get("passed", float(c["overall"]) >= 60)),
            )
            for c in cards[:3]
        ],
        batch=BatchInsight(
            most_missed=most_missed, interviews_this_week=int(stats["interviews_this_week"] or 0) if stats else 0
        ),
        default_role=role_id,
        default_role_label=role.label,
    )


async def progress(db: Database, content: Content, user_id: UUID) -> ProgressView:
    async with db.as_user(user_id) as conn:
        cards = list(reversed(await _cards(conn, user_id)))  # oldest first
        hints = await conn.fetch(
            "select s.id, avg(cs.hints_used)::float as hints from public.code_submissions cs "
            "join public.rounds r on r.id = cs.round_id join public.interview_sessions s on s.id = r.session_id "
            "where s.user_id = $1 group by s.id, s.started_at order by s.started_at",
            user_id,
        )
        rank = None
        if cards:
            latest = cards[-1]
            rank = await conn.fetchval("select public.batch_rank($1, $2)", latest["role"], float(latest["overall"]))
    by_area = []
    for key, label in AREAS:
        vals = [float(c["per_round"][key]["score"]) for c in cards if key in (c["per_round"] or {})]
        if vals:
            by_area.append(FromTo(label=label, **{"from": vals[0]}, to=vals[-1]))
    habits = []
    if hints:
        habits.append(
            FromTo(
                label="Hints used per problem", **{"from": round(hints[0]["hints"], 1)}, to=round(hints[-1]["hints"], 1)
            )
        )
    batch_rank = None
    if rank is not None and cards:
        role = content.roles.get(cards[-1]["role"])
        batch_rank = f"Top {max(1, round(float(rank)))}% of {role.label if role else 'your role'} mocks this month"
    return ProgressView(
        overall_by_interview=[float(c["overall"]) for c in cards],
        by_area=by_area,
        habits=habits,
        batch_rank=batch_rank,
    )


PATTERN_LABELS = {
    "arrays_hashing": "Arrays & hashing",
    "two_pointers": "Two pointers",
    "sliding_window": "Sliding window",
    "stack": "Stack",
    "binary_search": "Binary search",
    "linked_list": "Linked list",
    "trees": "Trees",
    "heaps": "Heaps",
    "graphs": "Graphs",
    "backtracking": "Backtracking",
    "dp": "Dynamic programming",
    "greedy": "Greedy",
    "intervals": "Intervals",
}


async def practice_patterns(db: Database, user_id: UUID) -> list[PatternProgress]:
    async with db.as_user(user_id) as conn:
        rows = await conn.fetch(
            "select p.pattern, count(v.id) as total, count(v.id) filter (where exists ("
            "  select 1 from public.code_submissions cs where cs.variant_id = v.id)) as done "
            "from public.problems p join public.problem_variants v on v.problem_id = p.id "
            "group by p.pattern order by p.pattern"
        )
    # code_submissions is filtered by RLS to this user's rows, so "done" counts only their attempts.
    return [
        PatternProgress(label=PATTERN_LABELS.get(r["pattern"], r["pattern"]), done=r["done"], total=r["total"])
        for r in rows
    ]


async def practice_topics(db: Database, content: Content, user_id: UUID) -> list[SubjectProgress]:
    async with db.as_user(user_id) as conn:
        rows = await conn.fetch(
            "select subject, avg(avg_score)::float as pct from public.topic_scores where user_id = $1 group by subject",
            user_id,
        )
    have = {r["subject"]: round(r["pct"]) for r in rows}
    subjects = list(dict.fromkeys(s for role in content.roles.values() for s in role.subjects))
    return [SubjectProgress(label=s, percent=have.get(s, 0)) for s in subjects]
