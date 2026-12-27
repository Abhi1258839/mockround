"""Interview sessions: create, read, hints, submit, move forward, finish.

Interview state lives in Postgres (interview_sessions.current_round and rounds.details); see
docs/DECISIONS.md for why Phase 4 kept it there instead of Redis. Round 1's AI pieces (live twists,
judge, interviewer, explanation grading) are in app/ai and app/services/round1.py.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import asyncpg

from app.ai import interviewer
from app.ai.conversation import may_be_aside, reply_to_aside
from app.ai.llm import LLM, Embedder, LLMError
from app.ai.spoken import for_mode
from app.config import Settings
from app.content import Content
from app.db.pool import Conn, Database
from app.schemas import (
    Assessment,
    ChatRequest,
    ChatResponse,
    CodingProblemView,
    CodingView,
    CreateSessionRequest,
    Example,
    FundamentalsTopicResult,
    HintResponse,
    JudgeReview,
    NextRequest,
    ProblemView,
    RoundOneResult,
    SessionView,
    SubmitRequest,
)
from app.services import round1, round2, round3, scoring
from app.services.code_runner import CodeRunner
from app.services.errors import SessionError

ROUND_ORDER = ["coding", "fundamentals", "resume"]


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
    db: Database,
    settings: Settings,
    content: Content,
    user_id: UUID,
    name: str | None,
    req: CreateSessionRequest,
    twists: bool = False,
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
                        round1.new_problem_state(v["id"], i, twists, settings.twist_budget_seconds)
                        for i, v in enumerate(picked)
                    ],
                    "current": 0,
                    "stage": "solve",
                    "result": None,
                }
            elif kind == "fundamentals":
                details = await round2.new_state(conn, content, user_id, req.role)
            elif kind == "resume":
                doc, _, _, sample = await round3.resume_doc(conn, content.sample_resume, resume_id)
                details = round3.new_state(doc, sample)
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


_variants = round1.load_variants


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
    rnd = await round1.resolve_overdue(conn, rnd)
    d = rnd["details"]
    ids = [UUID(p["variant_id"]) for p in d["problems"]]
    variants = await _variants(conn, ids)
    subs = {
        s["problem_index"]: s
        for s in await conn.fetch("select * from public.code_submissions where round_id = $1", rnd["id"])
    }
    problems = []
    for i, p in enumerate(d["problems"]):
        v = await round1.served_problem(conn, p, variants[UUID(p["variant_id"])])
        s = subs.get(i)
        problems.append(
            CodingProblemView(
                index=i,
                problem=problem_view(v),
                preparing=p.get("prep") == "pending",
                assessments=[Assessment.model_validate(a) for a in p.get("fu_assess") or [] if a],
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
            view.fundamentals = await round2.view(conn, rounds["fundamentals"])
        if "resume" in rounds:
            view.resume = await round3.view(conn, content.sample_resume, sess, rounds["resume"])
    return view


async def current_round(db: Database, user_id: UUID, session_id: UUID) -> str | None:
    async with db.service() as conn:
        sess = await _session_row(conn, session_id, user_id)
    if sess["status"] != "active":
        raise SessionError(409, "This interview has already finished.")
    cur: str | None = sess["current_round"]
    return cur


# ---------------------------------------------------------------- coding actions


async def check_owner(db: Database, user_id: UUID, session_id: UUID) -> None:
    async with db.service() as conn:
        await _session_row(conn, session_id, user_id)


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
        if p.get("prep") == "pending":
            raise SessionError(409, "Your problem is still being prepared.")
        if p["hints_used"] >= scoring.MAX_HINTS:
            raise SessionError(409, f"You've used all {scoring.MAX_HINTS} hints for this problem.")
        hint = (await round1.served_problem(conn, p))["hints"][p["hints_used"]]
        p["hints_used"] += 1
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        return HintResponse(hint=hint, hints_used=p["hints_used"])


async def submit_code(
    db: Database,
    llm: LLM | None,
    user_id: UUID,
    session_id: UUID,
    req: SubmitRequest,
    runner: CodeRunner | None = None,
) -> JudgeReview:
    # 1. Check the rules and read what the judge needs (short transaction, no LLM call inside).
    async with db.service() as conn:
        sess, rnd = await _active_coding(conn, session_id, user_id)
        d = rnd["details"]
        if req.problem_index != d["current"] or d["stage"] != "solve":
            raise SessionError(409, "This problem has already been submitted.")
        p = d["problems"][req.problem_index]
        if p.get("prep") == "pending":
            raise SessionError(409, "Your problem is still being prepared.")
        problem = await round1.served_problem(conn, p)
        approach = await round1.load_turns(conn, rnd["id"], round1.topic(req.problem_index, "solve"))

    llm = for_mode(llm, sess["mode"])

    # 2. The judge: a separate call on the strong model (can take 10-40 s on the free tier).
    try:
        review = await round1.review_code(llm, problem, req.code, req.language, approach, runner)
    except LLMError as e:
        raise SessionError(503, e.user_message) from e
    approach_given = req.approach_given or any(t.speaker == "user" for t in approach)

    # 3. Save, unless something else moved the round on meanwhile (double click, time up).
    async with db.service() as conn:
        sess, rnd = await _active_coding(conn, session_id, user_id)
        d = rnd["details"]
        if req.problem_index != d["current"] or d["stage"] != "solve":
            raise SessionError(409, "This problem has already been submitted.")
        p = d["problems"][req.problem_index]
        p["approach_given"] = approach_given
        review.followups = round1.check_claimed_complexity(review, approach)
        p["followups"] = review.followups[: scoring.FOLLOWUPS_PER_PROBLEM]
        p["fu_index"], p["fu_probes"], p["fu_done"] = 0, 0, not p["followups"]
        # Live judge: the approach is graded by the judge now; each follow-up answer is judged as it comes.
        p["approach_points"] = None if review.placeholder else review.approach_score
        p["fu_assess"] = [None] * len(p["followups"])
        explanation = round1.explanation_from_state(p)
        await conn.execute(
            "insert into public.code_submissions (round_id, variant_id, problem_index, language, code, hints_used, "
            "review, explanation, score, fully_correct) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)",
            rnd["id"],
            problem["id"],
            req.problem_index,
            req.language,
            req.code,
            p["hints_used"],
            review.model_dump(),
            explanation,
            scoring.problem_score(review, explanation, p["hints_used"]),
            review.fully_correct,
        )
        if p["followups"]:
            await round1.add_turn(
                conn,
                rnd["id"],
                "ai",
                p["followups"][0],
                round1.topic(req.problem_index, "followup"),
                sess["started_at"],
            )
        d["stage"] = "review"
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        return review


async def chat(
    db: Database, llm: LLM | None, settings: Settings, user_id: UUID, session_id: UUID, req: ChatRequest
) -> ChatResponse:
    """One student message to the Round 1 interviewer and its reply. The server owns the rules:
    which follow-up is current, at most one probe per follow-up, and a cap on messages per problem."""
    i = req.problem_index
    async with db.service() as conn:
        sess, rnd = await _active_coding(conn, session_id, user_id)
        d = rnd["details"]
        if i != d["current"] or d["stage"] not in ("solve", "review"):
            raise SessionError(409, "That problem isn't open for discussion now.")
        p = d["problems"][i]
        stage = "solve" if d["stage"] == "solve" else "followup"
        turns = await round1.load_turns(conn, rnd["id"], round1.topic(i, stage))
        problem = await round1.served_problem(conn, p)
        sub = await conn.fetchrow(
            "select code, review from public.code_submissions where round_id = $1 and problem_index = $2",
            rnd["id"],
            i,
        )
    llm = for_mode(llm, sess["mode"])
    user_turns = sum(1 for t in turns if t.speaker == "user")
    ai_lines: list[str] = []
    action = "probe"
    assessment: interviewer.AssessOut | None = None
    asked_complexity = False
    try:
        if stage == "solve":
            if not turns:
                ai_lines.append(interviewer.APPROACH_QUESTION)  # recorded so the transcript is complete
            history = turns if turns else [interviewer.Turn(speaker="ai", text=interviewer.APPROACH_QUESTION)]
            history = [*history, interviewer.Turn(speaker="user", text=req.text)]
            if user_turns >= settings.max_chat_turns_per_problem:
                reply = interviewer.SOLVE_LAST
            elif not may_be_aside(req.text) and (
                challenge := round1.complexity_challenge(p, history, req.code, req.language)
            ):
                reply = challenge
                asked_complexity = True
            elif llm is None:
                reply = (interviewer.SOLVE_LINES + [interviewer.SOLVE_LAST])[
                    min(user_turns, len(interviewer.SOLVE_LINES))
                ]
            else:
                started = rnd["started_at"]
                left = 45 - int((datetime.now(UTC) - started).total_seconds() // 60) if started else 45
                reply = await interviewer.solve_reply(
                    llm, problem, req.code, req.language, history, max(0, left), p["hints_used"]
                )
        else:
            if p.get("fu_done"):
                return ChatResponse(
                    reply="That's all my questions on this one. Move on when you're ready.",
                    followup_index=p.get("fu_index", 0),
                    followups_done=True,
                )
            question = p["followups"][p["fu_index"]]
            current = _since_last(turns, question) + [interviewer.Turn(speaker="user", text=req.text)]
            aside = await reply_to_aside(llm, question, current)
            if aside is not None:
                reply, action = aside, "aside"  # nothing to judge: the question stays open
            elif llm is None:
                reply, action = "Okay.", "next"
            else:
                # Every answer is judged before any points are given.
                assessment = await interviewer.assess_followup(
                    llm,
                    question,
                    problem,
                    sub["code"] if sub else "",
                    req.language,
                    sub["review"] if sub else {},
                    current,
                )
                reply, action = assessment.say, assessment.action
    except LLMError as e:
        raise SessionError(503, e.user_message) from e

    async with db.service() as conn:
        sess, rnd = await _active_coding(conn, session_id, user_id)
        d = rnd["details"]
        if i != d["current"] or (d["stage"] == "solve") != (stage == "solve"):
            raise SessionError(409, "The interview moved on. Refresh the page.")
        p = d["problems"][i]
        t = round1.topic(i, stage)
        for line in ai_lines:
            await round1.add_turn(conn, rnd["id"], "ai", line, t, sess["started_at"])
        await round1.add_turn(conn, rnd["id"], "user", req.text, t, sess["started_at"])
        result: Assessment | None = None
        if assessment is not None:
            q = p["followups"][p["fu_index"]]
            result = Assessment(question=q, score=assessment.score, verdict=assessment.verdict, note=assessment.note)
            p.setdefault("fu_assess", [None] * len(p["followups"]))[p["fu_index"]] = result.model_dump()
        if stage == "solve":
            p["approach_given"] = True
            p["complexity_asked"] = p.get("complexity_asked", False) or asked_complexity
        elif action == "aside":
            pass
        elif action == "probe" and p.get("fu_probes", 0) < 1:
            p["fu_probes"] = p.get("fu_probes", 0) + 1
        else:
            p["fu_index"] += 1
            p["fu_probes"] = 0
            if p["fu_index"] < len(p["followups"]):
                reply = f"{reply} {p['followups'][p['fu_index']]}".strip()
            else:
                p["fu_index"] = len(p["followups"]) - 1
                p["fu_done"] = True
                reply = f"{reply} That's all my questions on this one.".strip()
        await round1.add_turn(conn, rnd["id"], "ai", reply, t, sess["started_at"])
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        explanation = score = None
        if result is not None:
            explanation, score = await round1.rescore(conn, rnd["id"], i, p)
        return ChatResponse(
            reply=reply,
            followup_index=p.get("fu_index", 0),
            followups_done=bool(p.get("fu_done")),
            assessment=result,
            explanation=explanation,
            score=score,
        )


def _since_last(turns: list[interviewer.Turn], question: str) -> list[interviewer.Turn]:
    """The exchange on the current follow-up: from the last AI turn that asked it."""
    for k in range(len(turns) - 1, -1, -1):
        if turns[k].speaker == "ai" and question in turns[k].text:
            return turns[k:]
    return [interviewer.Turn(speaker="ai", text=question)]


async def _record_followups(
    conn: Conn, rnd: asyncpg.Record, index: int, answered: int, graded: float | None = None
) -> None:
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
    explanation = graded if graded is not None else scoring.explanation_score(bool(p.get("approach_given")), answered)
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


async def _grade_current_problem(db: Database, llm: LLM | None, user_id: UUID, session_id: UUID) -> float | None:
    """Explanation points of the problem under review, from the judged approach and judged follow-up answers.
    None when the live judge wasn't used (no AI key): the count-based formula applies then."""
    async with db.service() as conn:
        sess = await _session_row(conn, session_id, user_id)
        if sess["status"] != "active" or sess["current_round"] != "coding":
            return None
        rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = 'coding'", session_id)
        if rnd is None or rnd["details"]["stage"] != "review":
            return None
        p = rnd["details"]["problems"][rnd["details"]["current"]]
    return round1.explanation_from_state(p) if p.get("approach_points") is not None else None


async def advance(
    db: Database,
    settings: Settings,
    content: Content,
    user_id: UUID,
    session_id: UUID,
    req: NextRequest,
    llm: LLM | None = None,
    embedder: Embedder | None = None,
) -> None:
    graded = await _grade_current_problem(db, llm, user_id, session_id)
    await round3.finalize(db, llm, embedder, user_id, session_id)
    async with db.service() as conn:
        sess = await _session_row(conn, session_id, user_id, lock=True)
        if sess["status"] != "active":
            raise SessionError(409, "This interview has already finished.")
        cur = sess["current_round"]
        rounds = await _rounds(conn, session_id)
        rnd = rounds[cur]
        cutoff = settings.cutoff(sess["difficulty"])

        if req.end_interview:
            await _close_round(conn, settings, content, sess, rnd, req, cutoff, graded)
            await _finish(conn, content, sess)
            return

        if cur == "coding":
            d = rnd["details"]
            if d["stage"] == "review" and (req.followups_answered is not None or graded is not None):
                await _record_followups(conn, rnd, d["current"], req.followups_answered or 0, graded)
                graded, req = None, req.model_copy(update={"followups_answered": None})
            if d["stage"] == "solve" and not req.finish_round:
                raise SessionError(409, "Submit your code first.")
            if d["stage"] == "review" and d["current"] == 0 and not req.finish_round:
                d["current"], d["stage"] = 1, "solve"
                await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
                return
            if d["stage"] != "result":
                await _close_round(conn, settings, content, sess, rnd, req, cutoff, graded)
                return
            # Stage is "result": continue to the next round. Not clearing means practice mode.
            if not d["result"]["cleared"]:
                await conn.execute(
                    "update public.interview_sessions set practice_mode = true where id = $1", session_id
                )
        else:
            await _close_round(conn, settings, content, sess, rnd, req, cutoff)

        nxt = next_round(list(sess["rounds_selected"]), cur)
        if nxt is None:
            await _finish(conn, content, sess)
            return
        await conn.execute("update public.interview_sessions set current_round = $1 where id = $2", nxt, session_id)
        await conn.execute(
            "update public.rounds set started_at = now() where session_id = $1 and kind = $2", session_id, nxt
        )


async def _close_round(
    conn: Conn,
    settings: Settings,
    content: Content,
    sess: asyncpg.Record,
    rnd: asyncpg.Record,
    req: NextRequest,
    cutoff: int,
    graded: float | None = None,
) -> None:
    """Score the current round with what's been done so far."""
    if rnd["ended_at"] is not None:
        return
    kind = rnd["kind"]
    if kind == "coding":
        d = rnd["details"]
        if d["stage"] == "review" and (req.followups_answered is not None or graded is not None):
            await _record_followups(conn, rnd, d["current"], req.followups_answered or 0, graded)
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
        d = rnd["details"] or {}
        results = round2.results_so_far(d) if d.get("plan") else (req.fundamentals or [])
        role = content.role(sess["role"])
        weights = role.subjects if role else {}
        score = scoring.fundamentals_score(results, weights)
        await conn.execute(
            "update public.rounds set details = $1, score = $2, ended_at = now() where id = $3",
            {**d, "finished": True, "topics": [r.model_dump() for r in results]},
            score,
            rnd["id"],
        )
        await _update_topic_scores(conn, sess["user_id"], results)
    elif kind == "resume":
        await round3.close(conn, settings, sess, rnd)


async def _update_topic_scores(conn: Conn, user_id: UUID, results: list[FundamentalsTopicResult]) -> None:
    """A running average that leans on recent interviews: the new score counts for at least a quarter,
    so a topic stops being a weak spot soon after the student fixes it."""
    for r in results:
        await conn.execute(
            "insert into public.topic_scores (user_id, subject, topic, attempts, avg_score) values ($1,$2,$3,1,$4) "
            "on conflict (user_id, subject, topic) do update set "
            "avg_score = (topic_scores.avg_score * least(topic_scores.attempts, 3) + excluded.avg_score) "
            "/ (least(topic_scores.attempts, 3) + 1), "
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


def _practice_link(subject: str, topic: str) -> str:
    from urllib.parse import urlencode

    return "/practice?" + urlencode({"subject": subject, "topic": topic})


def _resume_compare(d: dict[str, Any]) -> dict[str, Any]:
    res = d.get("result") or {}
    if not res:
        return {}
    out: dict[str, Any] = {
        "absolute": res.get("absolute"),
        "groups": res.get("groups", []),
        "college": res.get("college"),
    }
    weight = float(res.get("college_weight") or 0)
    if res.get("college_factor") is not None and weight > 0:
        out["college_max"] = round(weight * 100, 1)
        out["college_points"] = round(weight * float(res["college_factor"]), 1)
    answers = round((1 - weight) * 100) if out.get("college_max") else 100
    if res.get("relative") is not None:
        out.update(relative=res["relative"], peers=res.get("peers"), college_relative=res.get("college_relative"))
        out["compare_note"] = (
            f"Your answers count {answers}%: half rubric, half compared with similar projects for this role."
        )
    else:
        out["compare_note"] = (
            f"Your answers count {answers}% (rubric only). Comparison with other students unlocks after "
            f"{res.get('min_needed', 50)} interviews for this role ({res.get('others', 0)} so far)."
        )
    if out.get("college_max"):
        basis = (
            "ranked against past students' colleges"
            if res.get("college_factor_basis") == "relative"
            else ("from a fixed scale by tier and NIRF rank until there is enough data")
        )
        out["compare_note"] += f" College factor: {basis}."
    return out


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
        if kind == "resume":
            per_round[kind].update(_resume_compare(r["details"] or {}))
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
        topics = [
            FundamentalsTopicResult.model_validate(t) for t in rounds["fundamentals"]["details"].get("topics", [])
        ]
        topics.sort(key=scoring.topic_score)
        for t in reversed(topics):
            if scoring.topic_score(t) >= 60 and t.depth_reached >= 3:
                strengths.append(f"{t.subject}: reached depth {t.depth_reached} of 4 on {t.topic}")
        for t in topics:
            if scoring.topic_score(t) < 50 or t.skipped:
                fixes.append({"text": f"{t.subject}: {t.topic}", "href": _practice_link(t.subject, t.topic)})
    if "resume" in rounds and rounds["resume"]["score"] is not None:
        judged = sorted((rounds["resume"]["details"] or {}).get("judged", {}).values(), key=lambda j: -j["score"])
        if judged and judged[0].get("strength") and judged[0]["score"] >= 60:
            strengths.append(judged[0]["strength"])
        weakest = judged[-1] if judged else None
        if weakest and weakest.get("fix") and weakest["score"] < 70:
            fixes.append({"text": weakest["fix"], "href": "/practice?mode=resume"})
        elif not judged or float(rounds["resume"]["score"]) < 70:
            fixes.append(
                {"text": "Go deeper on your projects: trade-offs, scale and failures", "href": "/practice?mode=resume"}
            )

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
