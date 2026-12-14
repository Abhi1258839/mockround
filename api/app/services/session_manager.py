"""Interview sessions: create, read, hints, submit, move forward, finish.

Phase 2 keeps the interview state in Postgres (interview_sessions.current_round and rounds.details).
Phase 4 moves live state to Redis and adds the WebSocket interviewer; the rules here stay the same.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import asyncpg

from app.ai.judge_stub import placeholder_review
from app.config import Settings
from app.content import Content
from app.db.pool import Conn, Database
from app.schemas import (
    CodingProblemView,
    CodingView,
    CreateSessionRequest,
    DepthLevelView,
    Example,
    FundamentalsTopicResult,
    FundamentalsTopicView,
    FundamentalsView,
    HintResponse,
    JudgeReview,
    NextRequest,
    ProblemView,
    ResumeRoundView,
    RoundOneResult,
    SessionView,
    SubmitRequest,
)
from app.services import scoring
from app.services.round3 import claims_for, parsed_resume_from

ROUND_ORDER = ["coding", "fundamentals", "resume"]
GOOD_REPLIES = ["Right.", "Good.", "Okay.", "Noted."]


class SessionError(Exception):
    """A request that breaks the interview rules. ``status`` is the HTTP status to return."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def ordered(rounds: list[str]) -> list[str]:
    return [r for r in ROUND_ORDER if r in rounds]


def next_round(rounds: list[str], current: str) -> str | None:
    order = ordered(rounds)
    i = order.index(current) if current in order else -1
    return order[i + 1] if 0 <= i < len(order) - 1 else None


# ---------------------------------------------------------------- create


async def pick_variants(conn: Conn, user_id: UUID, rng: random.Random | None = None) -> list[dict[str, Any]]:
    """Two verified variants: one easy/medium (easy preferred), then one medium.
    Variants this user has already seen are used only when nothing unseen is left."""
    rng = rng or random.Random()
    rows = await conn.fetch(
        "select v.id, v.difficulty, p.pattern from public.problem_variants v "
        "join public.problems p on p.id = v.problem_id where v.verified"
    )
    seen_rows = await conn.fetch(
        "select distinct (pr->>'variant_id')::uuid as id from public.rounds r "
        "join public.interview_sessions s on s.id = r.session_id, "
        "jsonb_array_elements(coalesce(r.details->'problems', '[]'::jsonb)) pr "
        "where s.user_id = $1 and r.kind = 'coding'",
        user_id,
    )
    seen = {r["id"] for r in seen_rows}
    variants = [dict(r) for r in rows]
    rng.shuffle(variants)
    # Unseen first, then seen; stable sort keeps the shuffle within each group.
    variants.sort(key=lambda v: v["id"] in seen)

    def first(pred: Any, exclude: set[UUID]) -> dict[str, Any] | None:
        return next((v for v in variants if pred(v) and v["id"] not in exclude), None)

    one = first(lambda v: v["difficulty"] == "easy", set()) or first(lambda v: v["difficulty"] == "medium", set())
    if one is None:
        raise SessionError(503, "The problem bank is empty. Load the seed data first.")
    two = first(lambda v: v["difficulty"] == "medium" and v["pattern"] != one["pattern"], {one["id"]}) or first(
        lambda v: v["difficulty"] in ("medium", "easy"), {one["id"]}
    )
    if two is None:
        raise SessionError(503, "The problem bank needs at least two verified variants.")
    return [one, two]


async def create_session(
    db: Database, settings: Settings, content: Content, user_id: UUID, name: str | None, req: CreateSessionRequest
) -> UUID:
    if content.role(req.role) is None:
        raise SessionError(400, f"Unknown role {req.role}")
    rounds = ordered(list(dict.fromkeys(req.rounds)))
    async with db.service() as conn:
        await conn.execute(
            "insert into public.profiles (id, name) values ($1, $2) on conflict (id) do nothing", user_id, name
        )
        today = await conn.fetchval(
            "select count(*) from public.interview_sessions where user_id = $1 "
            "and started_at >= date_trunc('day', now())",
            user_id,
        )
        if today >= settings.daily_interview_limit:
            raise SessionError(
                429, f"You've reached today's limit of {settings.daily_interview_limit} interviews. Try again tomorrow."
            )
        resume_id = await conn.fetchval(
            "select id from public.resumes where user_id = $1 order by created_at desc limit 1", user_id
        )
        if "resume" in rounds and resume_id is None:
            raise SessionError(400, "Upload a resume for round 3, or untick the Resume round.")
        sid: UUID = await conn.fetchval(
            "insert into public.interview_sessions (user_id, role, difficulty, mode, language, resume_id, "
            "rounds_selected, current_round) values ($1,$2,$3,$4,$5,$6,$7,$8) returning id",
            user_id,
            req.role,
            req.difficulty,
            req.mode,
            req.language,
            resume_id,
            rounds,
            rounds[0],
        )
        for kind in rounds:
            details: dict[str, Any] = {}
            if kind == "coding":
                picked = await pick_variants(conn, user_id)
                details = {
                    "problems": [
                        {"variant_id": str(v["id"]), "hints_used": 0, "approach_given": False} for v in picked
                    ],
                    "current": 0,
                    "stage": "solve",
                    "result": None,
                }
            await conn.execute(
                "insert into public.rounds (session_id, kind, details, started_at) values ($1, $2, $3, $4)",
                sid,
                kind,
                details,
                datetime.now(UTC) if kind == rounds[0] else None,
            )
    return sid


# ---------------------------------------------------------------- read


async def _session_row(conn: Conn, session_id: UUID, user_id: UUID, lock: bool = False) -> asyncpg.Record:
    row = await conn.fetchrow(
        "select * from public.interview_sessions where id = $1 and user_id = $2" + (" for update" if lock else ""),
        session_id,
        user_id,
    )
    if row is None:
        raise SessionError(404, "Interview not found")
    record: asyncpg.Record = row
    return record


async def _rounds(conn: Conn, session_id: UUID) -> dict[str, asyncpg.Record]:
    rows = await conn.fetch("select * from public.rounds where session_id = $1", session_id)
    return {r["kind"]: r for r in rows}


async def _variants(conn: Conn, ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    rows = await conn.fetch(
        "select v.*, p.pattern from public.problem_variants v join public.problems p on p.id = v.problem_id "
        "where v.id = any($1::uuid[])",
        ids,
    )
    return {r["id"]: dict(r) for r in rows}


def problem_view(v: dict[str, Any]) -> ProblemView:
    return ProblemView(
        id=v["id"],
        title=v["title"],
        difficulty=v["difficulty"],
        pattern=str(v["pattern"]).replace("_", " ").capitalize(),
        statement=[p.strip() for p in v["statement"].split("\n\n") if p.strip()],
        examples=[Example(**e) for e in (v["examples"] or [])],
        constraints=[c.strip() for c in (v["constraints"] or "").splitlines() if c.strip()],
        starter_code=v["starter_code"] or {},
    )


async def _coding_view(conn: Conn, rnd: asyncpg.Record) -> CodingView:
    d = rnd["details"]
    ids = [UUID(p["variant_id"]) for p in d["problems"]]
    variants = await _variants(conn, ids)
    subs = {
        s["problem_index"]: s
        for s in await conn.fetch("select * from public.code_submissions where round_id = $1", rnd["id"])
    }
    problems = []
    for i, p in enumerate(d["problems"]):
        v = variants[UUID(p["variant_id"])]
        s = subs.get(i)
        problems.append(
            CodingProblemView(
                index=i,
                problem=problem_view(v),
                hints_used=p["hints_used"],
                hints=list(v["hints"][: p["hints_used"]]),
                submitted=s is not None,
                code=s["code"] if s else None,
                review=JudgeReview.model_validate(s["review"]) if s and s["review"] else None,
                explanation=float(s["explanation"]) if s and s["explanation"] is not None else None,
                score=float(s["score"]) if s and s["score"] is not None else None,
                fully_correct=s["fully_correct"] if s else None,
            )
        )
    return CodingView(
        current=d["current"],
        stage=d["stage"],
        started_at=rnd["started_at"],
        problems=problems,
        result=RoundOneResult.model_validate(d["result"]) if d.get("result") else None,
    )


def fundamentals_topics(content: Content, role: str) -> list[FundamentalsTopicView]:
    return [
        FundamentalsTopicView(
            subject=t.subject,
            topic=t.topic,
            levels=[
                DepthLevelView(question=lv.question, nudge=lv.nudge, good_reply=GOOD_REPLIES[i % len(GOOD_REPLIES)])
                for i, lv in enumerate(t.levels)
            ],
        )
        for t in content.topics_for_role(role)
    ]


async def _resume_view(conn: Conn, content: Content, sess: asyncpg.Record, rnd: asyncpg.Record) -> ResumeRoundView:
    row = None
    if sess["resume_id"]:
        row = await conn.fetchrow("select * from public.resumes where id = $1", sess["resume_id"])
    if row is not None and row["parsed"]:
        resume = parsed_resume_from(row["parsed"], row["file_name"] or "Resume", row["created_at"])
        is_sample = False
    else:
        resume = parsed_resume_from(content.sample_resume, content.sample_resume["file_name"], None)
        is_sample = True
    return ResumeRoundView(
        started_at=rnd["started_at"],
        resume=resume,
        is_sample=is_sample,
        claims=claims_for(resume),
        score=float(rnd["score"]) if rnd["score"] is not None else None,
    )


async def get_session_view(
    db: Database, settings: Settings, content: Content, user_id: UUID, session_id: UUID
) -> SessionView:
    # Read as the user, so RLS applies. Variants (hints are server-only) are read by the service.
    async with db.as_user(user_id) as conn:
        sess = await _session_row(conn, session_id, user_id)
        rounds = await _rounds(conn, session_id)
    async with db.service() as conn:
        role = content.role(sess["role"])
        view = SessionView(
            id=sess["id"],
            role=sess["role"],
            role_label=role.label if role else sess["role"],
            difficulty=sess["difficulty"],
            mode=sess["mode"],
            language=sess["language"],
            rounds=ordered(list(sess["rounds_selected"])),
            status=sess["status"],
            practice_mode=sess["practice_mode"],
            started_at=sess["started_at"],
            cutoff=settings.cutoff(sess["difficulty"]),
            current_round=sess["current_round"],
        )
        if "coding" in rounds:
            view.coding = await _coding_view(conn, rounds["coding"])
        if "fundamentals" in rounds:
            r = rounds["fundamentals"]
            view.fundamentals = FundamentalsView(
                started_at=r["started_at"],
                topics=fundamentals_topics(content, sess["role"]),
                score=float(r["score"]) if r["score"] is not None else None,
            )
        if "resume" in rounds:
            view.resume = await _resume_view(conn, content, sess, rounds["resume"])
    return view


# ---------------------------------------------------------------- coding actions


async def _active_coding(conn: Conn, session_id: UUID, user_id: UUID) -> tuple[asyncpg.Record, asyncpg.Record]:
    sess = await _session_row(conn, session_id, user_id, lock=True)
    if sess["status"] != "active" or sess["current_round"] != "coding":
        raise SessionError(409, "The coding round isn't in progress.")
    rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = 'coding'", session_id)
    assert rnd is not None
    return sess, rnd


async def take_hint(db: Database, user_id: UUID, session_id: UUID, problem_index: int) -> HintResponse:
    async with db.service() as conn:
        _, rnd = await _active_coding(conn, session_id, user_id)
        d = rnd["details"]
        if problem_index != d["current"] or d["stage"] != "solve":
            raise SessionError(409, "Hints are only available while you're solving the current problem.")
        p = d["problems"][problem_index]
        if p["hints_used"] >= scoring.MAX_HINTS:
            raise SessionError(409, f"You've used all {scoring.MAX_HINTS} hints for this problem.")
        hints = await conn.fetchval("select hints from public.problem_variants where id = $1", UUID(p["variant_id"]))
        hint = hints[p["hints_used"]]
        p["hints_used"] += 1
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        return HintResponse(hint=hint, hints_used=p["hints_used"])


async def submit_code(db: Database, user_id: UUID, session_id: UUID, req: SubmitRequest) -> JudgeReview:
    async with db.service() as conn:
        _, rnd = await _active_coding(conn, session_id, user_id)
        d = rnd["details"]
        if req.problem_index != d["current"] or d["stage"] != "solve":
            raise SessionError(409, "This problem has already been submitted.")
        p = d["problems"][req.problem_index]
        variant = (await _variants(conn, [UUID(p["variant_id"])]))[UUID(p["variant_id"])]
        starter = (variant["starter_code"] or {}).get(req.language, "")
        review = placeholder_review(req.code, starter, variant)
        explanation = scoring.explanation_score(req.approach_given, 0)
        await conn.execute(
            "insert into public.code_submissions (round_id, variant_id, problem_index, language, code, hints_used, "
            "review, explanation, score, fully_correct) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)",
            rnd["id"],
            variant["id"],
            req.problem_index,
            req.language,
            req.code,
            p["hints_used"],
            review.model_dump(),
            explanation,
            scoring.problem_score(review, explanation, p["hints_used"]),
            review.fully_correct,
        )
        p["approach_given"] = req.approach_given
        d["stage"] = "review"
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        return review


async def _record_followups(conn: Conn, rnd: asyncpg.Record, index: int, answered: int) -> None:
    d = rnd["details"]
    p = d["problems"][index]
    sub = await conn.fetchrow(
        "select id, review, hints_used from public.code_submissions where round_id = $1 and problem_index = $2",
        rnd["id"],
        index,
    )
    if sub is None:
        return
    review = JudgeReview.model_validate(sub["review"])
    explanation = scoring.explanation_score(bool(p.get("approach_given")), answered)
    await conn.execute(
        "update public.code_submissions set explanation = $1, score = $2 where id = $3",
        explanation,
        scoring.problem_score(review, explanation, sub["hints_used"]),
        sub["id"],
    )


async def _coding_result(conn: Conn, rnd: asyncpg.Record, cutoff: int) -> RoundOneResult:
    d = rnd["details"]
    subs = {
        s["problem_index"]: s
        for s in await conn.fetch("select * from public.code_submissions where round_id = $1", rnd["id"])
    }
    scores: list[float] = []
    correct: list[bool] = []
    reviews: list[JudgeReview | None] = []
    for i in range(len(d["problems"])):
        s = subs.get(i)
        scores.append(float(s["score"]) if s else 0.0)
        correct.append(bool(s and s["fully_correct"]))
        reviews.append(JudgeReview.model_validate(s["review"]) if s else None)
    hints = [p["hints_used"] for p in d["problems"]]
    return scoring.round_one_result(scores, correct, cutoff, reviews, hints)


# ---------------------------------------------------------------- moving forward


async def advance(
    db: Database, settings: Settings, content: Content, user_id: UUID, session_id: UUID, req: NextRequest
) -> None:
    async with db.service() as conn:
        sess = await _session_row(conn, session_id, user_id, lock=True)
        if sess["status"] != "active":
            raise SessionError(409, "This interview has already finished.")
        cur = sess["current_round"]
        rounds = await _rounds(conn, session_id)
        rnd = rounds[cur]
        cutoff = settings.cutoff(sess["difficulty"])

        if req.end_interview:
            await _close_round(conn, content, sess, rnd, req, cutoff)
            await _finish(conn, content, sess)
            return

        if cur == "coding":
            d = rnd["details"]
            if d["stage"] == "review" and req.followups_answered is not None:
                await _record_followups(conn, rnd, d["current"], req.followups_answered)
            if d["stage"] == "solve" and not req.finish_round:
                raise SessionError(409, "Submit your code first.")
            if d["stage"] == "review" and d["current"] == 0 and not req.finish_round:
                d["current"], d["stage"] = 1, "solve"
                await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
                return
            if d["stage"] != "result":
                await _close_round(conn, content, sess, rnd, req, cutoff)
                return
            # Stage is "result": continue to the next round. Not clearing means practice mode.
            if not d["result"]["cleared"]:
                await conn.execute(
                    "update public.interview_sessions set practice_mode = true where id = $1", session_id
                )
        else:
            await _close_round(conn, content, sess, rnd, req, cutoff)

        nxt = next_round(list(sess["rounds_selected"]), cur)
        if nxt is None:
            await _finish(conn, content, sess)
            return
        await conn.execute("update public.interview_sessions set current_round = $1 where id = $2", nxt, session_id)
        await conn.execute(
            "update public.rounds set started_at = now() where session_id = $1 and kind = $2", session_id, nxt
        )


async def _close_round(
    conn: Conn, content: Content, sess: asyncpg.Record, rnd: asyncpg.Record, req: NextRequest, cutoff: int
) -> None:
    """Score the current round with what's been done so far."""
    if rnd["ended_at"] is not None:
        return
    kind = rnd["kind"]
    if kind == "coding":
        d = rnd["details"]
        if d["stage"] == "review" and req.followups_answered is not None:
            await _record_followups(conn, rnd, d["current"], req.followups_answered)
        result = await _coding_result(conn, rnd, cutoff)
        d["stage"], d["result"] = "result", result.model_dump()
        await conn.execute(
            "update public.rounds set details = $1, score = $2, passed = $3, ended_at = now() where id = $4",
            d,
            result.average,
            result.cleared,
            rnd["id"],
        )
    elif kind == "fundamentals":
        results = req.fundamentals or []
        role = content.role(sess["role"])
        weights = role.subjects if role else {}
        score = scoring.fundamentals_score(results, weights)
        await conn.execute(
            "update public.rounds set details = $1, score = $2, ended_at = now() where id = $3",
            {"topics": [r.model_dump() for r in results]},
            score,
            rnd["id"],
        )
        await _update_topic_scores(conn, sess["user_id"], results)
    elif kind == "resume":
        answered = req.resume_answered or 0
        await conn.execute(
            "update public.rounds set details = $1, score = $2, ended_at = now() where id = $3",
            {"answered": answered},
            scoring.resume_score(answered),
            rnd["id"],
        )


async def _update_topic_scores(conn: Conn, user_id: UUID, results: list[FundamentalsTopicResult]) -> None:
    for r in results:
        await conn.execute(
            "insert into public.topic_scores (user_id, subject, topic, attempts, avg_score) values ($1,$2,$3,1,$4) "
            "on conflict (user_id, subject, topic) do update set "
            "avg_score = (topic_scores.avg_score * topic_scores.attempts + excluded.avg_score) / (topic_scores.attempts + 1), "
            "attempts = topic_scores.attempts + 1",
            user_id,
            r.subject,
            r.topic,
            scoring.topic_score(r),
        )


async def _finish(conn: Conn, content: Content, sess: asyncpg.Record) -> None:
    rounds = await _rounds(conn, sess["id"])
    scored = {k: r for k, r in rounds.items() if r["score"] is not None}
    status = "completed" if scored else "abandoned"
    await conn.execute(
        "update public.interview_sessions set status = $1, current_round = null, ended_at = now() where id = $2",
        status,
        sess["id"],
    )
    if scored:
        await build_scorecard(conn, content, sess["id"])


# ---------------------------------------------------------------- scorecard


async def build_scorecard(conn: Conn, content: Content, session_id: UUID) -> None:
    """Phase 2 scorecard: real per-round and overall scores, simple rule-based strengths and fixes.
    Phase 7 moves this to the worker and adds LLM-written feedback, moments and filler words."""
    sess = await conn.fetchrow("select * from public.interview_sessions where id = $1", session_id)
    assert sess is not None
    rounds = await _rounds(conn, session_id)
    per_round: dict[str, dict[str, Any]] = {}
    for kind, r in rounds.items():
        if r["score"] is None:
            continue
        per_round[kind] = {"score": round(float(r["score"]))}
        if kind == "coding":
            per_round[kind]["passed"] = bool(r["passed"])
    overall = scoring.overall_score({k: v["score"] for k, v in per_round.items()})
    role = content.role(sess["role"])
    verdict = scoring.verdict(overall, role.label if role else sess["role"], sess["difficulty"])

    strengths: list[str] = []
    fixes: list[dict[str, str]] = []
    if "coding" in rounds and rounds["coding"]["score"] is not None:
        d = rounds["coding"]["details"]
        subs = await conn.fetch(
            "select problem_index, fully_correct, hints_used from public.code_submissions where round_id = $1 "
            "order by problem_index",
            rounds["coding"]["id"],
        )
        for s in subs:
            n = s["problem_index"] + 1
            if s["fully_correct"] and s["hints_used"] == 0:
                strengths.append(f"Problem {n} solved without hints")
            elif not s["fully_correct"]:
                fixes.append({"text": f"Problem {n}: correctness on tricky inputs", "href": "/practice"})
        missing = len(d["problems"]) - len(subs)
        if missing:
            fixes.append({"text": "Finish both problems inside 45 minutes", "href": "/practice"})
    if "fundamentals" in rounds and rounds["fundamentals"]["score"] is not None:
        topics = sorted(rounds["fundamentals"]["details"].get("topics", []), key=lambda t: t["depth_reached"])
        for t in reversed(topics):
            if t["depth_reached"] >= 3 and not t["skipped"]:
                strengths.append(f"{t['subject']}: reached depth {t['depth_reached']} of 4 on {t['topic']}")
        for t in topics:
            if t["depth_reached"] <= 2 or t["skipped"]:
                fixes.append({"text": f"{t['subject']}: {t['topic']}", "href": "/practice"})
    if "resume" in rounds and rounds["resume"]["score"] is not None:
        if float(rounds["resume"]["score"]) >= 70:
            strengths.append("Solid, specific answers about your own projects")
        else:
            fixes.append({"text": "Go deeper on your projects: trade-offs, scale and failures", "href": "/practice"})

    await conn.execute(
        "insert into public.scorecards (session_id, overall, per_round, strengths, fixes, moments, filler_words, verdict) "
        "values ($1,$2,$3,$4,$5,'[]'::jsonb,'{}'::jsonb,$6) on conflict (session_id) do update set "
        "overall = excluded.overall, per_round = excluded.per_round, strengths = excluded.strengths, "
        "fixes = excluded.fixes, verdict = excluded.verdict",
        session_id,
        overall,
        per_round,
        strengths[:2],
        fixes[:3],
        verdict,
    )
