"""Round 3: resume deep-dive (CLAUDE.md 10). Server-driven 7-step ladder on the 3-4 strongest claims.

The interviewer (fast model) suggests per answer whether to probe once or climb, and writes the question.
The server has the last word: it checks quotes, probes short, hedged or "we"-only answers, asks about
contradictions, skips steps the student already answered and, when time is short, asks the steps that
tell us most. When a claim is done, the judge (strong model) scores it in the background on
ownership, depth, clarity and honesty (0-100). Round 3 = 50% that absolute score + 50% relative score
from compare.py, while the relative half is hidden until enough data exists.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.ai import resume_ai as ai
from app.ai.conversation import reply_to_aside
from app.ai.interviewer import Turn
from app.ai.llm import LLM, Embedder, LLMError
from app.ai.spoken import for_mode
from app.config import Settings, get_settings
from app.content import get_content
from app.db.pool import Conn, Database
from app.schemas import (
    ParsedResume,
    ResumeClaimView,
    ResumeExperience,
    ResumeProject,
    ResumeRoundView,
    TalkRequest,
)
from app.services import compare, evidence
from app.services.errors import SessionError
from app.services.talk_common import (
    active_round,
    add_line,
    chat_lines,
    check_seq,
    save_aside,
    seconds_since,
    topic_turns,
)

log = logging.getLogger(__name__)
MAX_CLAIMS = 4
# Which steps say most about the student when there isn't time for all (higher first to keep).
STEP_VALUE = {1: 6, 6: 5, 3: 4, 5: 3, 2: 2, 4: 1}
MIN_ANSWER_SECONDS = 20.0
_tasks: dict[tuple[UUID, int], asyncio.Task[None]] = {}


# ---------------------------------------------------------------- resume helpers


def parsed_resume_from(doc: dict[str, Any], file_name: str, uploaded_at: datetime | None) -> ParsedResume:
    days = (datetime.now(UTC) - uploaded_at).days if uploaded_at else 0
    projects = [
        ResumeProject(
            id=str(p.get("id") or p["name"].lower().replace(" ", "-")),
            name=p["name"],
            summary=p.get("summary") or ", ".join(p.get("claims", [])[:1]) or "",
            stack=list(p.get("stack", [])),
            type=p.get("type") or "",
            ownership=p.get("ownership") or "",
        )
        for p in doc.get("projects", [])
    ]
    return ParsedResume(
        file_name=file_name,
        uploaded_days_ago=max(0, days),
        projects=projects,
        skills=list(doc.get("skills", [])),
        experience=[ResumeExperience.model_validate(e) for e in doc.get("experience", [])],
    )


def pick_claims(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """The strongest, most checkable claims: projects with the richest detail first, then experience."""
    projects = list(doc.get("projects", []))
    projects.sort(key=lambda p: -(len(p.get("stack", [])) + len(p.get("claims", [])) + bool(p.get("ownership"))))
    claims = [
        {
            "id": str(p.get("id") or p["name"]),
            "name": p["name"],
            "summary": p.get("summary", ""),
            "stack": list(p.get("stack", [])),
            "type": p.get("type") or "project",
            "ownership": p.get("ownership", ""),
        }
        for p in projects[:MAX_CLAIMS]
    ]
    for e in doc.get("experience", []):
        if len(claims) >= 3:
            break
        claims.append(
            {
                "id": f"exp-{len(claims)}",
                "name": f"{e.get('title', 'Your role')} at {e.get('org', 'your internship')}",
                "summary": "",
                "stack": [],
                "type": "internship",
                "ownership": e.get("title", ""),
            }
        )
    return claims


async def resume_doc(
    conn: Conn, content_sample: dict[str, Any], resume_id: UUID | None
) -> tuple[dict[str, Any], str, datetime | None, bool]:
    row = await conn.fetchrow("select * from public.resumes where id = $1", resume_id) if resume_id else None
    if row is not None and row["parsed"] and row["parsed"].get("projects"):
        return row["parsed"], row["file_name"] or "Resume", row["created_at"], False
    return content_sample, content_sample.get("file_name", "Sample resume"), None, True


def new_state(doc: dict[str, Any], sample: bool) -> dict[str, Any]:
    return {
        "claims": pick_claims(doc),
        "skills": list(doc.get("skills", [])),
        "sample": sample,
        "current": 0,
        "step": 0,
        "probed": False,
        "claim_started": None,
        "judged": {},
        "finished": False,
        "seq": 0,
    }


# ---------------------------------------------------------------- choosing the next question (pure)


def next_step(step: int, covered: set[int], seconds_left: float, seconds_per_answer: float) -> int | None:
    """The next ladder step, or None when the claim is done. If the remaining steps don't fit in the
    time left, only the most telling ones are kept, still asked in ladder order."""
    left = [s for s in range(step + 1, len(ai.LADDER)) if s not in covered]
    slots = max(1, int(seconds_left / max(seconds_per_answer, MIN_ANSWER_SECONDS)))
    kept = sorted(left, key=lambda s: -STEP_VALUE[s])[:slots]
    return min(kept) if kept else None


def already_answered(out: ai.LadderOut, step: int, answer: str) -> set[int]:
    """Later steps the answer already dealt with. The quote must be the student's and say something.
    The Check step is never skipped: it tests whether a skill is real."""
    found = set()
    for c in out.covers:
        i = ai.LADDER.index(c.step) if c.step in ai.LADDER else -1
        if step < i < len(ai.LADDER) - 1 and len(evidence.words(c.quote)) >= 4 and evidence.said(c.quote, answer):
            found.add(i)
    return found


def contradiction(out: ai.LadderOut, claim: dict[str, Any], earlier: list[Turn], answer: str) -> str | None:
    """A question about two statements that can't both be true, if both were really made."""
    latest = evidence.exact(out.latest_quote or "", answer)
    if len(latest.split()) < 3:
        return None
    before = out.earlier_quote or ""
    for t in earlier:
        q = evidence.exact(before, t.text) if t.speaker == "user" else ""
        if len(q.split()) >= 3 and not evidence.repeats(q, [latest]):
            return f'Earlier you said "{q}", and just now "{latest}". Help me put those together: which is right?'
    q = evidence.exact(before, f"{claim.get('ownership', '')}\n{claim.get('summary', '')}")
    if len(q.split()) >= 3 and not evidence.repeats(q, [latest]):
        return f'Your resume says "{q}", and just now you said "{latest}". Help me put those together: which is right?'
    return None


def probe_reason(step: int, s: evidence.Signals) -> tuple[str, str]:
    """(what the interviewer should press on, the scripted question for it), or two empty strings."""
    if s.dont_know:
        return "", ""
    if step == 1 and s.we_only:
        return (
            'They only said "we". Find out what they personally built.',
            'You said "we" there. Which part did you write yourself?',
        )
    if s.vague:
        return (
            "The answer is vague. Ask for one concrete detail.",
            "Can you be more specific? Give me a concrete example.",
        )
    return "", ""


# ---------------------------------------------------------------- the conversation


async def talk(
    db: Database,
    llm: LLM | None,
    embedder: Embedder | None,
    settings: Settings,
    user_id: UUID,
    session_id: UUID,
    req: TalkRequest,
) -> None:
    if req.action == "skip":
        raise SessionError(400, "Skipping isn't available in the resume round.")
    async with db.service() as conn:
        sess, rnd = await active_round(conn, session_id, user_id, "resume")
        d = rnd["details"]
        if not d.get("claims"):
            raise SessionError(409, "No resume claims to discuss. Check your resume and start a new interview.")
        if d["finished"]:
            if req.action in ("end", "start"):
                return
            raise SessionError(409, "This round is finished.")
        if req.action == "start" and d["claim_started"] is not None:
            return
        if req.action == "answer" and d["claim_started"] is None:
            raise SessionError(409, "The round hasn't started yet.")
        if req.action == "answer" and not req.text.strip():
            raise SessionError(400, "Type an answer first.")
        i, step = d["current"], d["step"]
        turns = await topic_turns(conn, rnd["id"], f"r{i}") if req.action == "answer" else []
    interviewer = for_mode(llm, sess["mode"])
    time_left = settings.resume_minutes * 60 - seconds_since(rnd["started_at"])

    move_claim = req.action == "end"
    say = ""
    action = "next"
    target: int | None = None
    covered = set(d.get("covered", []))
    challenged = bool(d.get("challenged"))
    if req.action == "answer":
        claim = d["claims"][i]
        answer = req.text.strip()
        elapsed = seconds_since(d["claim_started"])
        overtime = elapsed > settings.resume_claim_seconds
        can_probe = not d["probed"] and not overtime
        history = [*turns, Turn(speaker="user", text=answer)]
        question = next((t.text for t in reversed(turns) if t.speaker == "ai"), claim["name"])
        aside = await reply_to_aside(interviewer, question, history)
        if aside is not None:
            async with db.service() as conn:
                sess, rnd = await active_round(conn, session_id, user_id, "resume")
                await save_aside(conn, sess, rnd, d, f"r{i}", step, answer, aside)
            return
        pace = elapsed / sum(1 for t in history if t.speaker == "user")
        left = min(settings.resume_claim_seconds - elapsed, time_left)
        planned = target = next_step(step, covered, left, pace)
        focus, scripted = probe_reason(step, evidence.signals(answer))
        if interviewer is None:
            action, say = ("probe", scripted) if can_probe and scripted else ("next", "")
        else:
            try:
                out = await ai.ladder_reply(interviewer, claim, step, planned, can_probe, history, focus)
            except LLMError as e:
                raise SessionError(503, e.user_message) from e
            action, say = out.action, out.say
            covered |= already_answered(out, step, answer)
            target = next_step(step, covered, left, pace)
            clash = contradiction(out, claim, turns, answer) if can_probe and not challenged else None
            if clash:
                action, say, challenged = "probe", clash, True
            elif can_probe and scripted and action == "next":
                action, say = "probe", scripted
            elif action == "probe" and not can_probe:
                action, say = "next", ""  # it wrote a probe, which isn't the next step's question
            elif action == "next" and target != planned:
                say = ""
        if action == "next" and (target is None or overtime):
            move_claim = True
        elif action == "next" and target is not None and not say:
            say = f"Okay. {ai.template_question(claim, target, d['skills'])}"

    async with db.service() as conn:
        sess, rnd = await active_round(conn, session_id, user_id, "resume")
        now = rnd["details"]
        check_seq(d, now)
        d = now
        started = sess["started_at"]
        judge_index: int | None = None
        if req.action == "start":
            d["claim_started"] = datetime.now(UTC).isoformat()
            say = ai.template_question(d["claims"][0], 0, d["skills"])
        else:
            if req.action == "answer":
                await add_line(conn, rnd["id"], "user", req.text.strip(), f"r{i}", step, started)
            has_answers = req.action == "answer" or bool(await topic_turns(conn, rnd["id"], f"r{i}"))
            if move_claim or time_left <= 0:
                judge_index = i if has_answers else None
                nxt = i + 1
                if req.action != "end" and time_left > 45 and nxt < len(d["claims"]):
                    d.update(current=nxt, step=0, probed=False, claim_started=datetime.now(UTC).isoformat())
                    d.update(covered=[], challenged=False)
                    say = f"Okay. Let's talk about something else. {ai.template_question(d['claims'][nxt], 0, d['skills'])}"
                else:
                    d["finished"] = True
                    say = (
                        "That's time. Thank you, that's the end of this round."
                        if req.action == "end" or time_left <= 45
                        else ("That's all I wanted to ask. Thank you, that's the end of this round.")
                    )
            else:
                d["covered"], d["challenged"] = sorted(covered), challenged
                if action == "probe":
                    d["probed"] = True
                else:
                    assert target is not None
                    d["step"], d["probed"] = target, False
        await add_line(conn, rnd["id"], "ai", say, f"r{d['current']}", d["step"], started)
        d["seq"] = d.get("seq", 0) + 1
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
    if judge_index is not None:
        start_judging(db, llm, embedder, session_id, judge_index)


# ---------------------------------------------------------------- judging (background) and closing


def start_judging(db: Database, llm: LLM | None, embedder: Embedder | None, session_id: UUID, index: int) -> None:
    key = (session_id, index)
    if key in _tasks:
        return
    task = asyncio.create_task(_judge_safely(db, llm, embedder, session_id, index))
    _tasks[key] = task
    task.add_done_callback(lambda _t: _tasks.pop(key, None))


async def _judge_safely(db: Database, llm: LLM | None, embedder: Embedder | None, session_id: UUID, index: int) -> None:
    try:
        await judge_claim(db, llm, embedder, session_id, index)
    except Exception:  # the close step re-judges anything missing
        log.exception("claim judging failed session=%s claim=%d", session_id, index)


async def judge_claim(db: Database, llm: LLM | None, embedder: Embedder | None, session_id: UUID, index: int) -> None:
    async with db.service() as conn:
        sess = await conn.fetchrow("select * from public.interview_sessions where id = $1", session_id)
        rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = 'resume'", session_id)
        assert sess is not None and rnd is not None
        d = rnd["details"]
        if str(index) in d.get("judged", {}):
            return
        turns = await topic_turns(conn, rnd["id"], f"r{index}")
        college = await conn.fetchval("select college from public.profiles where id = $1", sess["user_id"])
    if not any(t.speaker == "user" for t in turns):
        return
    claim = d["claims"][index]
    judge = for_mode(llm, sess["mode"])
    j = ai.heuristic_claim(turns) if judge is None else await ai.judge_claim(judge, claim, turns)
    record = {"project_type": claim.get("type"), "stack": claim.get("stack"), "ownership": claim.get("ownership")}
    embedding: list[float] | None = None
    if embedder is not None and not d.get("sample") and llm is not None and get_settings().resume_compare_store:
        try:
            embedding = (await embedder.embed([ai.embed_text(record)]))[0]
        except LLMError:
            log.warning("embedding failed; record stored without it session=%s", session_id)
    async with db.service() as conn:
        await conn.fetchrow("select id from public.interview_sessions where id = $1 for update", session_id)
        rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = 'resume'", session_id)
        assert rnd is not None
        d = rnd["details"]
        d.setdefault("judged", {})[str(index)] = {
            "name": claim["name"],
            "score": j.total,
            "parts": {k: getattr(j, k) for k in ("ownership", "depth", "clarity", "honesty")},
            "reason": j.reason,
            "strength": j.strength,
            "fix": j.fix,
            "ai": llm is not None,
        }
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        if not d.get("sample") and llm is not None and get_settings().resume_compare_store:
            await compare.store_record(
                conn,
                session_id,
                sess["user_id"],
                index,
                sess["role"],
                get_content().college(college),
                claim,
                j.total,
                ai.scrub(j.reason),
                embedding,
            )


async def finalize(db: Database, llm: LLM | None, embedder: Embedder | None, user_id: UUID, session_id: UUID) -> None:
    """Before closing the round: wait for background judging, then judge any claim still missing."""
    async with db.service() as conn:
        sess = await conn.fetchrow(
            "select * from public.interview_sessions where id = $1 and user_id = $2", session_id, user_id
        )
        if sess is None or sess["current_round"] != "resume":
            return
        rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = 'resume'", session_id)
    if rnd is None or not rnd["details"].get("claims"):
        return
    pending = [t for (sid, _), t in list(_tasks.items()) if sid == session_id]
    if pending:
        await asyncio.wait(pending, timeout=60)
    d = rnd["details"]
    for i in range(min(d["current"] + 1, len(d["claims"]))):
        if str(i) not in d.get("judged", {}):
            try:
                await judge_claim(db, llm, embedder, session_id, i)
            except LLMError as e:
                raise SessionError(503, e.user_message) from e


async def close(conn: Conn, settings: Settings, sess: Any, rnd: Any) -> None:
    """Score Round 3 from the judged claims and the comparison (inside the advance transaction)."""
    d = rnd["details"] or {}
    judged = list((d.get("judged") or {}).values())
    if not d.get("claims"):  # interview created before Phase 5
        await conn.execute("update public.rounds set score = $1, ended_at = now() where id = $2", 40, rnd["id"])
        return
    absolute = round(sum(j["score"] for j in judged) / len(judged), 1) if judged else 0.0
    cmp: dict[str, Any] = {"others": 0, "relative": None, "college_relative": None, "peers": 0, "groups": []}
    weight = settings.resume_college_weight
    if judged:
        name = await conn.fetchval("select college from public.profiles where id = $1", sess["user_id"])
        college = get_content().college(name)
        cmp = await compare.compare_session(conn, settings, sess["id"], sess["user_id"], sess["role"], college)
        cmp["college"] = college.name if college else None
        cmp["college_tier"] = college.tier if college else None
    score = compare.combine(absolute, cmp["relative"], cmp.get("college_factor"), weight)
    cmp["college_weight"] = weight
    d["finished"] = True
    d["result"] = {"absolute": absolute, **cmp, "min_needed": settings.resume_compare_min_interviews}
    await conn.execute(
        "update public.rounds set details = $1, score = $2, ended_at = now() where id = $3", d, score, rnd["id"]
    )


async def view(conn: Conn, content_sample: dict[str, Any], sess: Any, rnd: Any) -> ResumeRoundView:
    doc, file_name, uploaded, sample = await resume_doc(conn, content_sample, sess["resume_id"])
    d = rnd["details"] or {}
    if d.get("sample"):
        doc, file_name, uploaded, sample = content_sample, content_sample.get("file_name", "Sample resume"), None, True
    return ResumeRoundView(
        started_at=rnd["started_at"],
        resume=parsed_resume_from(doc, file_name, uploaded),
        is_sample=sample,
        claims=[ResumeClaimView(id=c["id"], name=c["name"]) for c in d.get("claims", [])],
        current=d.get("current", 0),
        step=d.get("step", 0),
        finished=bool(d.get("finished")),
        chat=await chat_lines(conn, rnd["id"]),
        score=float(rnd["score"]) if rnd["score"] is not None else None,
    )
