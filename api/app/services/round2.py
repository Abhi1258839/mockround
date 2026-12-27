"""Round 2: CS fundamentals (CLAUDE.md 9). Server-driven depth ladder.

Each interview picks one topic per subject of the role (weighted random, favouring the student's weak
topics and avoiding ones asked recently). For each topic the interviewer (fast model) rewords the 4
ladder questions fresh; every answer is judged (strong model) against the fixed key points before the
server decides: one level deeper, one nudge aimed at what was missed, or move on. A live skill estimate
(skill.py) lets strong students open a topic at level 2; if they miss there, level 1 is asked. Time left after the planned topics goes to the subject whose score is least certain.
"""

from __future__ import annotations

import logging
import random
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from app.ai import fundamentals as ai
from app.ai.conversation import reply_to_aside
from app.ai.interviewer import Turn
from app.ai.llm import LLM, LLMError
from app.ai.spoken import for_mode
from app.config import Settings
from app.content import Content, Topic
from app.db.pool import Conn, Database
from app.schemas import FundamentalsTopicResult, FundamentalsTopicView, FundamentalsView, TalkRequest
from app.services import skill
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

LEVEL_WEIGHTS = (1.0, 1.5, 2.0, 2.5)  # deeper levels count more: "weighted by depth reached"
GOOD_SCORE = skill.GOOD_SCORE
NUDGED_CAP = 7.0  # an answer that needed a nudge can't score full marks
MAX_TOPICS = 5  # planned at the start
MAX_WITH_EXTRA = 8  # including topics added when time is left
EXTRA_TOPIC_SECONDS = 120  # don't open an extra topic with less time than this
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


History = dict[tuple[str, str], tuple[float, int]]  # (subject, topic) -> average score, attempts


def choose_topic(topics: list[Topic], weak: History, recent: set[tuple[str, str]], rng: random.Random) -> Topic:
    weights = []
    for t in topics:
        w = 1.0
        past = weak.get((t.subject, t.topic))
        if past is not None:
            w += max(0.0, (100 - past[0]) / 50)  # weak topics up to 3x as likely
        if (t.subject, t.topic) in recent:
            w *= 0.1
        weights.append(w)
    return rng.choices(topics, weights=weights)[0]


def pick_topics(
    content: Content,
    role_id: str,
    weak: History,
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
        t = choose_topic(content.topics[subject], weak, recent, rng)
        plan.append({"subject": subject, "topic": t.topic})
    return plan


def pick_extra(
    content: Content,
    role_id: str,
    d: dict[str, Any],
    weak: History,
    recent: set[tuple[str, str]],
    rng: random.Random | None = None,
) -> dict[str, str] | None:
    """One more topic for the time that's left, in the subject whose score is least certain."""
    role = content.role(role_id)
    if role is None or len(d["plan"]) >= MAX_WITH_EXTRA:
        return None
    asked = {(p["subject"], p["topic"]) for p in d["plan"]}
    left = {s: [t for t in content.topics.get(s, []) if (s, t.topic) not in asked] for s in role.subjects}
    done: dict[str, list[float]] = {}
    for r in d["results"]:
        done.setdefault(r["subject"], []).append(r["score"] or 0.0)
    subject = skill.best_extra_subject(role.subjects, done, {s for s, ts in left.items() if ts})
    if subject is None:
        return None
    return {"subject": subject, "topic": choose_topic(left[subject], weak, recent, rng or random.Random()).topic}


def missed_points(past: list[dict[str, Any]], subject: str, topic: str) -> list[str]:
    """Key points the student still missed the last time this topic came up (newest interview first)."""
    for details in past:
        idx = next(
            (i for i, p in enumerate(details.get("plan") or []) if (p["subject"], p["topic"]) == (subject, topic)), None
        )
        last = {n["level"]: n for n in details.get("notes") or [] if n["topic"] == idx}  # after the nudge, if any
        if idx is not None and last:
            weak = [n for _, n in sorted(last.items()) if n["score"] < GOOD_SCORE]
            return [m for n in weak for m in n.get("missing") or []][:3]
    return []


def topic_prior(d: dict[str, Any], weak: History, idx: int) -> skill.Belief:
    p = d["plan"][idx]
    finished = [skill.Belief(*b) for b in d.get("beliefs", [])]
    return skill.prior(weak.get((p["subject"], p["topic"])), finished)


def result_of(d: dict[str, Any], skipped: bool = False) -> dict[str, Any]:
    p = d["plan"][d["current"]]
    ls = skill.credited(d["level_scores"])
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


async def load_history(
    conn: Conn, user_id: UUID, before: UUID | None = None
) -> tuple[History, set[tuple[str, str]], list[dict[str, Any]]]:
    """What earlier interviews tell us: topic scores, topics asked too recently to repeat, and the last
    few rounds (for missed points). ``before`` leaves out the round in progress."""
    rows = await conn.fetch(
        "select subject, topic, avg_score, attempts from public.topic_scores where user_id = $1", user_id
    )
    weak: History = {(r["subject"], r["topic"]): (float(r["avg_score"] or 0), r["attempts"] or 0) for r in rows}
    past_rows = await conn.fetch(
        "select r.details from public.rounds r join public.interview_sessions s on s.id = r.session_id "
        "where s.user_id = $1 and r.kind = 'fundamentals' and r.id is distinct from $2 "
        "order by s.started_at desc limit 5",
        user_id,
        before,
    )
    past = [r["details"] or {} for r in past_rows]
    return weak, recent_topics(past, weak), past


def recent_topics(past: list[dict[str, Any]], weak: History) -> set[tuple[str, str]]:
    """Topics from the last 3 interviews, except weak ones that already had an interview's rest:
    those are due for another try."""
    out = set()
    for age, details in enumerate(past[:3]):
        for p in details.get("plan") or []:
            key = (p["subject"], p["topic"])
            if age == 0 or weak.get(key, (100.0, 0))[0] >= 60:
                out.add(key)
    return out


async def new_state(conn: Conn, content: Content, user_id: UUID, role: str) -> dict[str, Any]:
    weak, recent, _ = await load_history(conn, user_id)
    return {
        "plan": pick_topics(content, role, weak, recent),
        "current": 0,
        "level": 0,
        "nudged": False,
        "questions": None,
        "level_scores": [None, None, None, None],
        "topic_started": None,
        "results": [],
        "beliefs": [],  # skill estimate per finished topic
        "decisions": [],  # what the interviewer did after each answer, and why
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


async def _questions(llm: LLM | None, topic: Topic, missed: list[str]) -> list[dict[str, str]]:
    qs = ai.yaml_questions(topic)
    if llm is not None:
        try:
            qs = await ai.write_questions(llm, topic, missed)
        except LLMError:
            log.warning("fresh questions failed; using the topic file's questions topic=%s", topic.topic)
    return [q.model_dump() for q in qs]


def _start_topic(d: dict[str, Any], idx: int, questions: list[dict[str, str]], level: int) -> None:
    d.update(
        current=idx,
        level=level,
        nudged=False,
        questions=questions,
        level_scores=[None, None, None, None],
        topic_started=datetime.now(UTC).isoformat(),
    )


def _bridge(j: ai.AnswerJudgement | None, turn: int, step: int) -> str:
    """The few words before the next question: sometimes the student's own words, so it follows on."""
    if step < 0:
        return "Okay. Let's take a step back."
    if j is not None and j.quote and turn % 2 == 0:
        return f'Okay, "{j.quote}".'
    return ACKS[turn % len(ACKS)]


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
        weak, recent, past = await load_history(conn, user_id, rnd["id"])
    llm = for_mode(llm, sess["mode"])
    time_left = settings.fundamentals_minutes * 60 - seconds_since(rnd["started_at"])

    # 2. Judge the answer, decide the next move, and write what it needs (a nudge or a new topic's questions).
    judgement: ai.AnswerJudgement | None = None
    move = skill.Move("done", level + 1, "topic skipped" if req.action == "skip" else "round ended")
    score = 0.0
    scores = list(d["level_scores"])
    nudge = ""
    if req.action == "answer":
        turns = [*exchange, Turn(speaker="user", text=req.text.strip())]
        asked = d["questions"][level]
        topic = _topic(content, d, idx)
        aside = await reply_to_aside(llm, asked["question"], turns, topic.levels[level].key_points)
        if aside is not None:  # they asked something: answer it, grade nothing, keep the question open
            async with db.service() as conn:
                sess, rnd = await active_round(conn, session_id, user_id, "fundamentals")
                await save_aside(conn, sess, rnd, d, f"f{idx}", level + 1, req.text.strip(), aside)
            return
        if llm is None:
            judgement = ai.heuristic_judgement(req.text)
        else:
            try:
                judgement = await ai.judge_answer(llm, topic, level, asked["question"], turns)
            except LLMError as e:
                raise SessionError(503, e.user_message) from e
        score = min(judgement.score, NUDGED_CAP) if d["nudged"] else judgement.score
        scores[level] = max(score, scores[level] or 0.0)
        spent = seconds_since(d["topic_started"])
        budget = skill.topic_seconds(settings.fundamentals_topic_seconds, time_left + spent, len(d["plan"]) - idx)
        overtime = spent > budget
        move = skill.next_move(scores, level + 1, d["nudged"], overtime)
        if move.kind == "nudge":
            nudge = await ai.nudge_line(llm, asked["question"], asked["nudge"], judgement, turns)

    belief: skill.Belief | None = None
    extra: dict[str, str] | None = None
    next_idx = 0 if req.action == "start" else idx + 1
    next_questions: list[dict[str, str]] | None = None
    next_level = 0
    missed: list[str] = []
    if req.action == "start" or (req.action != "end" and move.kind == "done" and time_left > 30):
        ahead = {**d, "level_scores": scores, "beliefs": list(d.get("beliefs", [])), "results": list(d["results"])}
        if req.action != "start":
            if any(s is not None for s in scores):
                belief = skill.estimate(topic_prior(d, weak, idx), scores)
                ahead["beliefs"].append([belief.mean, belief.sd])
            ahead["results"].append(result_of(ahead, skipped=req.action == "skip"))
        if next_idx >= len(d["plan"]) and time_left > EXTRA_TOPIC_SECONDS:
            extra = pick_extra(content, sess["role"], ahead, weak, recent)
        if extra is not None:
            ahead["plan"] = [*d["plan"], extra]
        if next_idx < len(ahead["plan"]):
            p = ahead["plan"][next_idx]
            missed = missed_points(past, p["subject"], p["topic"])
            next_questions = await _questions(llm, _topic(content, ahead, next_idx), missed)
            next_level = skill.first_level(topic_prior(ahead, weak, next_idx), warm_up=next_idx == 0) - 1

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
            _start_topic(d, 0, next_questions, next_level)
            p = d["plan"][0]
            say = f"Let's start with {p['subject']}. {next_questions[next_level]['question']}"
        else:
            if req.action == "answer":
                assert judgement is not None
                await add_line(conn, rnd["id"], "user", req.text.strip(), f"f{idx}", level + 1, started)
                d["level_scores"] = scores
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
                d.setdefault("decisions", []).append(
                    {"topic": idx, "level": level + 1, "score": score, "move": move.kind, "to": move.level}
                    | {"why": move.reason}
                )
                log.info("ladder session=%s topic=%d level=%d score=%.0f %s", session_id, idx, level + 1, score, move)
            if req.action == "answer" and move.kind == "ask":
                d["level"], d["nudged"] = move.level - 1, False
                say = f"{_bridge(judgement, idx + level, move.level - 1 - level)} {d['questions'][d['level']]['question']}"
            elif req.action == "answer" and move.kind == "nudge":
                d["nudged"] = True
                say = nudge
            else:
                answered = any(s is not None for s in d["level_scores"])
                if req.action == "skip" or answered:
                    d["results"].append(result_of(d, skipped=req.action == "skip"))
                if belief is not None:
                    d.setdefault("beliefs", []).append([round(belief.mean, 2), round(belief.sd, 2)])
                if next_questions is not None:
                    if extra is not None:
                        d["plan"].append(extra)
                    _start_topic(d, next_idx, next_questions, next_level)
                    p = d["plan"][next_idx]
                    lead = "We have some time left, so one more on" if extra is not None else "Let's move on to"
                    again = " This topic came up in an earlier interview too." if missed else ""
                    say = f"Okay. {lead} {p['subject']}.{again} {next_questions[next_level]['question']}"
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
