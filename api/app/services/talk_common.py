"""Shared helpers for the server-driven conversations in Rounds 2 and 3."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import asyncpg

from app.ai.interviewer import Turn
from app.db.pool import Conn
from app.schemas import ChatLine
from app.services.errors import SessionError


async def add_line(
    conn: Conn, round_id: UUID, speaker: str, text: str, topic: str, depth: int | None, started: datetime
) -> None:
    await conn.execute(
        "insert into public.turns (round_id, speaker, text, topic, depth, t_offset_ms) values "
        "($1, $2, $3, $4, $5, (extract(epoch from (now() - $6::timestamptz)) * 1000)::int)",
        round_id,
        speaker,
        text,
        topic,
        depth,
        started,
    )


async def chat_lines(conn: Conn, round_id: UUID) -> list[ChatLine]:
    rows = await conn.fetch("select id, speaker, text from public.turns where round_id = $1 order by id", round_id)
    return [ChatLine(id=str(r["id"]), speaker=r["speaker"], text=r["text"]) for r in rows]


async def topic_turns(conn: Conn, round_id: UUID, topic: str, depth: int | None = None) -> list[Turn]:
    rows = await conn.fetch(
        "select speaker, text, depth from public.turns where round_id = $1 and topic = $2 order by id", round_id, topic
    )
    return [Turn(speaker=r["speaker"], text=r["text"]) for r in rows if depth is None or r["depth"] == depth]


async def active_round(conn: Conn, session_id: UUID, user_id: UUID, kind: str) -> tuple[asyncpg.Record, asyncpg.Record]:
    """The session and its round, locked, if that round is the one in progress."""
    sess = await conn.fetchrow(
        "select * from public.interview_sessions where id = $1 and user_id = $2 for update", session_id, user_id
    )
    if sess is None:
        raise SessionError(404, "Interview not found")
    if sess["status"] != "active" or sess["current_round"] != kind:
        raise SessionError(409, f"The {kind} round isn't in progress.")
    rnd = await conn.fetchrow("select * from public.rounds where session_id = $1 and kind = $2", session_id, kind)
    assert rnd is not None
    return sess, rnd


def seconds_since(ts: datetime | str | None) -> float:
    if ts is None:
        return 0.0
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts)
    return (datetime.now(UTC) - ts).total_seconds()


def check_seq(before: dict[str, Any], now: dict[str, Any]) -> None:
    if before.get("seq", 0) != now.get("seq", 0):
        raise SessionError(409, "The interview moved on meanwhile. Refresh the page.")


async def save_aside(
    conn: Conn, sess: Any, rnd: Any, before: dict[str, Any], topic: str, depth: int, text: str, reply: str
) -> None:
    """Record a student's question and the interviewer's reply without moving the round."""
    d = rnd["details"]
    check_seq(before, d)
    await add_line(conn, rnd["id"], "user", text, topic, depth, sess["started_at"])
    await add_line(conn, rnd["id"], "ai", reply, topic, depth, sess["started_at"])
    d["seq"] = d.get("seq", 0) + 1
    await conn.execute("update public.rounds set details = $1 where id = $2", d, rnd["id"])
