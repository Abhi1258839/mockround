"""Round 2: CS fundamentals (CLAUDE.md 9). Server-driven depth ladder.

Each interview picks one topic per subject of the role (weighted random, favouring the student's weak
topics and avoiding ones asked recently). For each topic the interviewer (fast model) rewords the 4
ladder questions fresh; every answer is scored 0-10 by the judge (strong model) against the fixed key
points before the server decides: go one level deeper, nudge once, or move on.
"""

from __future__ import annotations

import logging
import random
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from app.ai import fundamentals as ai
from app.ai.interviewer import Turn
from app.ai.llm import LLM, LLMError
from app.config import Settings
from app.content import Content, Topic
from app.db.pool import Conn, Database
from app.schemas import FundamentalsTopicResult, FundamentalsTopicView, FundamentalsView, TalkRequest
from app.services.errors import SessionError
from app.services.talk_common import active_round, add_line, chat_lines, check_seq, seconds_since, topic_turns

log = logging.getLogger(__name__)

LEVEL_WEIGHTS = (1.0, 1.5, 2.0, 2.5)  # deeper levels count more: "weighted by depth reached"
GOOD_SCORE = 6.0  # 0-10; at or above this the student goes one level deeper
NUDGED_CAP = 7.0  # an answer that needed a nudge can't score full marks
MAX_TOPICS = 5
ACKS = ["Okay.", "Right.", "Noted.", "Okay, next one."]


# ---------------------------------------------------------------- pure rules (unit tested)


def topic_score(level_scores: list[float | None]) -> float:
    """0-100. Each level's 0-10 score times its weight; levels never reached count 0."""
    got = sum((s or 0.0) / 10 * w for s, w in zip(level_scores, LEVEL_WEIGHTS, strict=False))
    return round(got / sum(LEVEL_WEIGHTS) * 100, 1)


def depth_reached(level_scores: list[float | None]) -> int:
    n = 0
    for s in level_scores:
        if s is None or s < GOOD_SCORE:
            break
        n += 1
    return n


def decide(score: float, nudged: bool, topic_overtime: bool) -> Literal["deeper", "nudge", "move_on"]:
    if score >= GOOD_SCORE:
        return "move_on" if topic_overtime else "deeper"
    if not nudged and not topic_overtime:
        return "nudge"
    return "move_on"


def pick_topics(
    content: Content,
    role_id: str,
    weak: dict[tuple[str, str], float],
    recent: set[tuple[str, str]],
    rng: random.Random | None = None,
) -> list[dict[str, str]]:
    """One topic per subject (up to MAX_TOPICS subjects, heavier subjects first)."""
    rng = rng or random.Random()
    role = content.role(role_id)
    if role is None:
        return []
    subjects = [(s, w) for s, w in role.subjects.items() if content.topics.get(s)]
    if len(subjects) > MAX_TOPICS:
        chosen: list[tuple[str, float]] = []
        pool = subjects[:]
        while len(chosen) < MAX_TOPICS:
            pick = rng.choices(pool, weights=[w for _, w in pool])[0]
            chosen.append(pick)
            pool.remove(pick)
        subjects = chosen
    subjects.sort(key=lambda sw: -sw[1])
    plan = []
    for subject, _ in subjects:
        topics = content.topics[subject]
        weights = []
        for t in topics:
            w = 1.0
            avg = weak.get((subject, t.topic))
            if avg is not None:
                w += max(0.0, (100 - avg) / 50)  # weak topics up to 3x as likely
            if (subject, t.topic) in recent:
                w *= 0.1
            weights.append(w)
        t = rng.choices(topics, weights=weights)[0]
        plan.append({"subject": subject, "topic": t.topic})
    return plan


def result_of(d: dict[str, Any], skipped: bool = False) -> dict[str, Any]:
    p = d["plan"][d["current"]]
    ls = d["level_scores"]
    return FundamentalsTopicResult(
        subject=p["subject"],
        topic=p["topic"],
        depth_reached=depth_reached(ls),
        skipped=skipped,
        score=topic_score(ls),
        level_scores=ls,
    ).model_dump()


def results_so_far(d: dict[str, Any]) -> list[FundamentalsTopicResult]:
    """Finished topics, plus the topic in progress if it has at least one judged answer."""
    out = [FundamentalsTopicResult.model_validate(r) for r in d.get("results", [])]
    if d.get("plan") and not d.get("finished") and any(s is not None for s in d.get("level_scores", [])):
        out.append(FundamentalsTopicResult.model_validate(result_of(d)))
    return out


# ---------------------------------------------------------------- state


async def new_state(conn: Conn, content: Content, user_id: UUID, role: str) -> dict[str, Any]:
    weak_rows = await conn.fetch(
        "select subject, topic, avg_score from public.topic_scores where user_id = $1", user_id
    )
    weak = {(r["subject"], r["topic"]): float(r["avg_score"] or 0) for r in weak_rows}
    recent_rows = await conn.fetch(
        "select p->>'subject' as subject, p->>'topic' as topic from ("
        "  select r.details from public.rounds r join public.interview_sessions s on s.id = r.session_id"
        "  where s.user_id = $1 and r.kind = 'fundamentals' order by s.started_at desc limit 3"
        ") x, jsonb_array_elements(coalesce(x.details->'plan', '[]'::jsonb)) p",
        user_id,
    )
    recent = {(r["subject"], r["topic"]) for r in recent_rows}
    return {
        "plan": pick_topics(content, role, weak, recent),
        "current": 0,
        "level": 0,
        "nudged": False,
        "questions": None,
        "level_scores": [None, None, None, None],
        "topic_started": None,
        "results": [],
        "finished": False,
        "ai": True,
        "seq": 0,
    }


def _topic(content: Content, d: dict[str, Any], idx: int) -> Topic:
    p = d["plan"][idx]
    t = content.find_topic(p["subject"], p["topic"])
    if t is None:
        raise SessionError(500, f"Topic {p['subject']} / {p['topic']} is missing from content.")
    return t


async def _questions(llm: LLM | None, topic: Topic) -> list[dict[str, str]]:
    qs = ai.yaml_questions(topic)
    if llm is not None:
        try:
            qs = await ai.write_questions(llm, topic)
        except LLMError:
            log.warning("fresh questions failed; using the topic file's questions topic=%s", topic.topic)
    return [q.model_dump() for q in qs]


def _start_topic(d: dict[str, Any], idx: int, questions: list[dict[str, str]]) -> None:
    d.update(
        current=idx,
        level=0,
        nudged=False,
        questions=questions,
        level_scores=[None, None, None, None],
        topic_started=datetime.now(UTC).isoformat(),
    )


# ---------------------------------------------------------------- the conversation


async def talk(
    db: Database,
    llm: LLM | None,
    settings: Settings,
    content: Content,
    user_id: UUID,
    session_id: UUID,
    req: TalkRequest,
) -> None:
    # 1. Read the state (no LLM call inside a transaction).
    async with db.service() as conn:
        sess, rnd = await active_round(conn, session_id, user_id, "fundamentals")
        d = rnd["details"] or {}
        if not d.get("plan"):
            d = await new_state(conn, content, user_id, sess["role"])
            await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
        if d["finished"]:
            if req.action in ("end", "start"):
                return
            raise SessionError(409, "This round is finished.")
        if req.action == "start" and d["questions"] is not None:
            return
        if req.action in ("answer", "skip") and d["questions"] is None:
            raise SessionError(409, "The round hasn't started yet.")
        if req.action == "answer" and not req.text.strip():
            raise SessionError(400, "Type an answer first.")
        idx, level = d["current"], d["level"]
        exchange = await topic_turns(conn, rnd["id"], f"f{idx}", level + 1) if req.action == "answer" else []
    time_left = settings.fundamentals_minutes * 60 - seconds_since(rnd["started_at"])

    # 2. AI calls: judge the answer, then (if moving to a new topic) write its questions.
    judgement: ai.AnswerJudgement | None = None
    choice: str = "move_on"
    if req.action == "answer":
        topic = _topic(content, d, idx)
        turns = [*exchange, Turn(speaker="user", text=req.text.strip())]
        question = d["questions"][level]["question"]
        if llm is None:
            judgement = ai.heuristic_judgement(req.text)
        else:
            try:
                judgement = await ai.judge_answer(llm, topic, level, question, turns)
            except LLMError as e:
                raise SessionError(503, e.user_message) from e
        score = min(judgement.score, NUDGED_CAP) if d["nudged"] else judgement.score
        overtime = seconds_since(d["topic_started"]) > settings.fundamentals_topic_seconds
        choice = decide(score, d["nudged"], overtime)
        if choice == "deeper" and level == 3:
            choice = "move_on"
    next_idx = 0 if req.action == "start" else idx + 1
    needs_next = (
        req.action == "start"
        or req.action != "end"
        and choice == "move_on"
        and next_idx < len(d["plan"])
        and time_left > 30
    )
    next_questions = await _questions(llm, _topic(content, d, next_idx)) if needs_next else None

    # 3. Save, unless the round moved on meanwhile.
    async with db.service() as conn:
        sess, rnd = await active_round(conn, session_id, user_id, "fundamentals")
        now = rnd["details"]
        check_seq(d, now)
        d = now
        started = sess["started_at"]
        say = ""
        if req.action == "start":
            assert next_questions is not None
            _start_topic(d, 0, next_questions)
            p = d["plan"][0]
            say = f"Let's start with {p['subject']}. {next_questions[0]['question']}"
        else:
            if req.action == "answer":
                assert judgement is not None
                await add_line(conn, rnd["id"], "user", req.text.strip(), f"f{idx}", level + 1, started)
                score = min(judgement.score, NUDGED_CAP) if d["nudged"] else judgement.score
                prev = d["level_scores"][level]
                d["level_scores"][level] = max(score, prev) if prev is not None else score
                d.setdefault("notes", []).append(
                    {
                        "topic": idx,
                        "level": level + 1,
                        "score": score,
                        "note": judgement.note,
                        "missing": judgement.missing,
                    }
                )
                d["ai"] = d.get("ai", True) and llm is not None
            if req.action == "answer" and choice == "deeper":
                d["level"], d["nudged"] = level + 1, False
                say = f"{ACKS[(idx + level) % len(ACKS)]} {d['questions'][level + 1]['question']}"
            elif req.action == "answer" and choice == "nudge":
                d["nudged"] = True
                say = d["questions"][level]["nudge"] or "Can you think about it a bit more?"
            else:
                answered = any(s is not None for s in d["level_scores"])
                if req.action == "skip" or answered:
                    d["results"].append(result_of(d, skipped=req.action == "skip"))
                if next_questions is not None:
                    _start_topic(d, next_idx, next_questions)
                    p = d["plan"][next_idx]
                    say = f"Okay. Let's move on to {p['subject']}. {next_questions[0]['question']}"
                else:
                    d["finished"] = True
                    say = (
                        "That's time for this round. Thank you."
                        if time_left <= 30 or req.action == "end"
                        else ("That's all for this round. Thank you.")
                    )
        topic_tag = f"f{d['current']}"
        await add_line(conn, rnd["id"], "ai", say, topic_tag, d["level"] + 1, started)
        d["seq"] = d.get("seq", 0) + 1
        await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])


async def view(conn: Conn, rnd: Any) -> FundamentalsView:
    d = rnd["details"] or {}
    plan = d.get("plan") or []
    done = {i: r for i, r in enumerate(d.get("results", []))}
    by_topic = {(r["subject"], r["topic"]): r for r in done.values()}
    topics = []
    for i, p in enumerate(plan):
        r = by_topic.get((p["subject"], p["topic"]))
        status: Literal["done", "current", "pending"] = (
            "done"
            if r or (d.get("finished") and i <= d.get("current", 0)) or i < d.get("current", 0)
            else "current"
            if i == d.get("current", 0) and not d.get("finished")
            else "pending"
        )
        topics.append(
            FundamentalsTopicView(
                subject=p["subject"],
                topic=p["topic"],
                status=status,
                depth_reached=r["depth_reached"] if r else None,
                skipped=bool(r and r["skipped"]),
            )
        )
    return FundamentalsView(
        started_at=rnd["started_at"],
        topics=topics,
        current=d.get("current", 0),
        level=d.get("level", 0) + 1,
        finished=bool(d.get("finished")),
        chat=await chat_lines(conn, rnd["id"]),
        score=float(rnd["score"]) if rnd["score"] is not None else None,
        ai_judged=bool(d.get("ai", True)),
    )
