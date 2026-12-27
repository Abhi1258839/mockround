"""Round 1 live pieces: problem preparation (live twists with verified fallback), the served problem,
the transcript, and calls to the judge and the explanation grader with safe fallbacks."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime
from typing import Any
from uuid import UUID

import asyncpg

from app.ai.interviewer import Turn
from app.ai.judge import judge_code
from app.ai.judge_stub import meaningful_lines, placeholder_review
from app.ai.llm import LLM, LLMError
from app.ai.twist import TwistOutcome, make_twist, served_from_twist
from app.config import Settings
from app.db.pool import Conn, Database
from app.schemas import JudgeReview
from app.services import evidence, scoring
from app.services.code_runner import CodeRunner

log = logging.getLogger("mockround.round1")
_tasks: set[asyncio.Task[None]] = set()


def new_problem_state(variant_id: UUID, index: int, twists: bool, budget: float) -> dict[str, Any]:
    return {
        "variant_id": str(variant_id),
        "hints_used": 0,
        "approach_given": False,
        "prep": "pending" if twists else "verified",
        "twist_id": None,
        # Problem 2 is prepared after problem 1, so it gets two budgets.
        "deadline": time.time() + budget * (index + 1) + 10,
        "followups": [],
        "fu_index": 0,
        "fu_probes": 0,
        "fu_done": False,
    }


async def load_variants(conn: Conn, ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    rows = await conn.fetch(
        "select v.*, p.pattern from public.problem_variants v join public.problems p on p.id = v.problem_id "
        "where v.id = any($1::uuid[])",
        ids,
    )
    return {r["id"]: dict(r) for r in rows}


async def served_problem(conn: Conn, p: dict[str, Any], variant: dict[str, Any] | None = None) -> dict[str, Any]:
    """What the student actually sees (and the judge uses): the checked twist, or the verified variant."""
    if variant is None:
        variant = (await load_variants(conn, [UUID(p["variant_id"])]))[UUID(p["variant_id"])]
    if p.get("prep") == "twist" and p.get("twist_id"):
        content = await conn.fetchval("select content from public.problem_twists where id = $1", UUID(p["twist_id"]))
        if content:
            return served_from_twist(variant, content)
    return variant


async def resolve_overdue(conn: Conn, rnd: asyncpg.Record) -> asyncpg.Record:
    """A twist that missed its deadline (slow model, or the server restarted mid-generation)
    falls back to the verified variant. Returns the (possibly updated) round row."""
    d = rnd["details"]
    changed = False
    for i, p in enumerate(d.get("problems", [])):
        if p.get("prep") == "pending" and time.time() > p.get("deadline", 0):
            p["prep"] = "verified"
            changed = True
            if i == 0:
                await conn.execute("update public.rounds set started_at = now() where id = $1", rnd["id"])
    if not changed:
        return rnd
    await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
    row: asyncpg.Record | None = await conn.fetchrow("select * from public.rounds where id = $1", rnd["id"])
    assert row is not None
    return row


def start_preparing(
    db: Database, llm: LLM | None, settings: Settings, session_id: UUID, runner: CodeRunner | None = None
) -> None:
    """Twist both problems in the background while the student reads the intro."""
    if llm is None or not settings.live_twists:
        return
    task = asyncio.create_task(prepare_problems(db, llm, settings, session_id, runner))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def prepare_problems(
    db: Database, llm: LLM, settings: Settings, session_id: UUID, runner: CodeRunner | None = None
) -> None:
    for i in (0, 1):
        try:
            await _prepare_one(db, llm, settings, session_id, i, runner)
        except Exception:  # never let a background task die silently; the deadline fallback covers it
            log.exception("twist preparation crashed session=%s problem=%d", session_id, i)


async def _prepare_one(
    db: Database, llm: LLM, settings: Settings, session_id: UUID, i: int, runner: CodeRunner | None
) -> None:
    async with db.service() as conn:
        rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = 'coding'", session_id)
        if rnd is None or len(rnd["details"]["problems"]) <= i:
            return
        p = rnd["details"]["problems"][i]
        if p.get("prep") != "pending":
            return
        variant = (await load_variants(conn, [UUID(p["variant_id"])]))[UUID(p["variant_id"])]

    t0 = time.monotonic()
    try:
        outcome = await asyncio.wait_for(
            make_twist(llm, variant, runner, settings.twist_rule_changes), settings.twist_budget_seconds
        )
    except TimeoutError:
        outcome = TwistOutcome(False, None, None, "timed out", [])
    except LLMError as e:
        outcome = TwistOutcome(False, None, None, f"llm error: {e}"[:300], [])
    ms = int((time.monotonic() - t0) * 1000)
    log.info("twist session=%s problem=%d passed=%s ms=%d reason=%s", session_id, i, outcome.passed, ms, outcome.reason)

    async with db.service() as conn:
        rnd = await conn.fetchrow(
            "select * from public.rounds where session_id = $1 and kind = 'coding' for update", session_id
        )
        assert rnd is not None
        twist_id: UUID = await conn.fetchval(
            "insert into public.problem_twists (round_id, problem_index, variant_id, passed, content, check_result, "
            "reason, ms) values ($1,$2,$3,$4,$5,$6,$7,$8) returning id",
            rnd["id"],
            i,
            variant["id"],
            outcome.passed,
            outcome.twist.model_dump() if outcome.twist else None,
            {**(outcome.check.model_dump() if outcome.check else {}), "mismatches": outcome.mismatches},
            outcome.reason,
            ms,
        )
        d = rnd["details"]
        p = d["problems"][i]
        if p.get("prep") != "pending":
            return  # the deadline fallback already served the verified variant
        p["prep"] = "twist" if outcome.passed else "verified"
        p["twist_id"] = str(twist_id) if outcome.passed else None
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        if i == 0:
            await conn.execute("update public.rounds set started_at = now() where id = $1", rnd["id"])


# ---------------------------------------------------------------- transcript


async def load_turns(conn: Conn, round_id: UUID, topic: str) -> list[Turn]:
    rows = await conn.fetch(
        "select speaker, text from public.turns where round_id = $1 and topic = $2 order by id", round_id, topic
    )
    return [Turn(speaker=r["speaker"], text=r["text"]) for r in rows]


async def add_turn(conn: Conn, round_id: UUID, speaker: str, text: str, topic: str, started: datetime) -> None:
    await conn.execute(
        "insert into public.turns (round_id, speaker, text, topic, t_offset_ms) values "
        "($1, $2, $3, $4, (extract(epoch from (now() - $5::timestamptz)) * 1000)::int)",
        round_id,
        speaker,
        text,
        topic,
        started,
    )


def topic(i: int, stage: str) -> str:
    return f"p{i}:{stage}"


# ---------------------------------------------------------------- judge and grader with fallbacks


async def review_code(
    llm: LLM | None,
    problem: dict[str, Any],
    code: str,
    language: str,
    approach: list[Turn],
    runner: CodeRunner | None = None,
) -> JudgeReview:
    starter = (problem.get("starter_code") or {}).get(language, "")
    if llm is None:
        return placeholder_review(code, starter, problem)
    # A one-line solution can be right, so when the code can be run only an untouched editor counts as empty.
    enough = 1 if runner is not None and runner.supports(language) else 3
    if meaningful_lines(code, starter) < enough:
        review = placeholder_review(code, starter, problem)  # nothing written: a real 0, no call needed
        review.placeholder = False
        return review
    approach_text = "\n".join(f"{t.speaker}: {t.text}" for t in approach)
    return await judge_code(llm, problem, code, language, approach_text, runner)


def complexity_challenge(p: dict[str, Any], turns: list[Turn], code: str, language: str) -> str | None:
    """Once per problem: the student claims a fast time complexity but their code has a loop inside a
    loop. It can still be right (a sliding window is), so this asks and never says it's wrong."""
    claim = evidence.claimed_time([t.text for t in turns if t.speaker == "user"])
    rank = evidence.complexity_rank(claim) if claim else None
    if p.get("complexity_asked") or claim is None or rank is None or rank > 3:
        return None
    line = evidence.nested_loop_line(code, language)
    if line is None:
        return None
    return f"You said {claim}. On line {line} there's a loop inside another loop. How do you get {claim} from that?"


def check_claimed_complexity(review: JudgeReview, turns: list[Turn]) -> list[str]:
    """The follow-ups, with one on complexity when what the student claimed before submitting doesn't
    match what the judge found in the code. It doesn't reveal which one is right."""
    claim = evidence.claimed_time([t.text for t in turns if t.speaker == "user"])
    if claim is None or review.placeholder or not review.followups:
        return review.followups
    mine, found = evidence.complexity_rank(claim), evidence.complexity_rank(review.efficiency.time)
    if mine is None or found is None or mine == found:
        return review.followups
    q = f"While solving it you told me {claim}. Go through the code you submitted: what is its time complexity, and why?"
    rest = list(review.followups)
    same = next((i for i, f in enumerate(rest) if "complexity" in f.lower()), len(rest) - 1)
    rest.pop(same)
    return [q, *rest]


def explanation_from_state(p: dict[str, Any]) -> float:
    """Explanation + follow-ups, out of 25: the judge's approach grade (0-7) plus each follow-up's judged
    score (0-10) scaled to an equal share of 18. Unanswered questions earn 0. Without the live judge
    (no AI key) the count-based formula is used instead."""
    if p.get("approach_points") is None:
        return float(scoring.explanation_score(bool(p.get("approach_given")), 0))
    questions = p.get("followups") or []
    judged = [a for a in p.get("fu_assess") or [] if a]
    share = 18 / len(questions) if questions else 0
    return float(round(p["approach_points"] + sum(a["score"] / 10 * share for a in judged)))


async def rescore(conn: Conn, round_id: UUID, index: int, p: dict[str, Any]) -> tuple[float, float]:
    """Store the new explanation points and problem score after a judged follow-up answer."""
    sub = await conn.fetchrow(
        "select id, review, hints_used from public.code_submissions where round_id = $1 and problem_index = $2",
        round_id,
        index,
    )
    assert sub is not None
    explanation = explanation_from_state(p)
    score = scoring.problem_score(JudgeReview.model_validate(sub["review"]), explanation, sub["hints_used"])
    await conn.execute(
        "update public.code_submissions set explanation = $1, score = $2 where id = $3", explanation, score, sub["id"]
    )
    return explanation, score
