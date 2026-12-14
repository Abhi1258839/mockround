"""Row Level Security, checked the way the browser would hit the database: as the
``authenticated`` role with a user's JWT claims (CLAUDE.md sections 6 and 14)."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import asyncpg
import pytest


@pytest.fixture
async def conn(database_url: str) -> AsyncIterator[asyncpg.Connection[Any]]:
    c = await asyncpg.connect(database_url)
    yield c
    await c.close()


async def make_user(conn: asyncpg.Connection[Any]) -> uuid.UUID:
    uid = uuid.uuid4()
    await conn.execute("insert into auth.users (id, email) values ($1, 'x@example.com')", uid)
    await conn.execute("select public.seed_demo_history($1)", uid)
    return uid


async def as_user(conn: asyncpg.Connection[Any], uid: uuid.UUID | None) -> None:
    if uid is None:
        await conn.execute("set local role anon")
        return
    await conn.execute("select set_config('request.jwt.claims', $1, true)", json.dumps({"sub": str(uid)}))
    await conn.execute("set local role authenticated")


async def test_signup_creates_profile(conn: asyncpg.Connection[Any]) -> None:
    uid = uuid.uuid4()
    await conn.execute(
        "insert into auth.users (id, email, raw_user_meta_data) values ($1, 'a@b.c', '{\"full_name\": \"Asha K\"}')",
        uid,
    )
    assert await conn.fetchval("select name from public.profiles where id = $1", uid) == "Asha K"


async def test_users_only_see_their_own_rows(conn: asyncpg.Connection[Any]) -> None:
    a, b = await make_user(conn), await make_user(conn)
    async with conn.transaction():
        await as_user(conn, a)
        for table in ("interview_sessions", "scorecards", "topic_scores", "rounds", "code_submissions"):
            rows = await conn.fetch(f"select * from public.{table}")
            assert rows, table
        owners = await conn.fetch("select distinct user_id from public.interview_sessions")
        assert [r["user_id"] for r in owners] == [a]
        assert await conn.fetchval("select count(*) from public.profiles") == 1
    del b


async def test_server_only_columns_are_hidden(conn: asyncpg.Connection[Any]) -> None:
    async with conn.transaction():
        await as_user(conn, await make_user(conn))
        assert await conn.fetchval("select count(*) from public.problem_variants") == 5
        assert await conn.fetchval("select count(title) from public.problem_variants") == 5
        for col in ("reference_solution", "tricky_inputs", "followups", "hints"):
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                async with conn.transaction():
                    await conn.fetch(f"select {col} from public.problem_variants")


async def test_unverified_variants_are_hidden(conn: asyncpg.Connection[Any]) -> None:
    async with conn.transaction():
        await conn.execute("update public.problem_variants set verified = false where title = 'Pair with gap'")
        await as_user(conn, await make_user(conn))
        assert await conn.fetchval("select count(*) from public.problem_variants") == 4
    await conn.execute("update public.problem_variants set verified = true")


async def test_browser_cannot_write_scores(conn: asyncpg.Connection[Any]) -> None:
    uid = await make_user(conn)
    sid = await conn.fetchval("select id from public.interview_sessions where user_id = $1", uid)
    attempts: list[tuple[str, list[Any]]] = [
        ("insert into public.interview_sessions (user_id, role) values ($1, 'sde-intern')", [uid]),
        ("update public.scorecards set overall = 100 where session_id = $1", [sid]),
        ("insert into public.topic_scores (user_id, subject, topic, avg_score) values ($1, 'X', 'Y', 100)", [uid]),
        ("update public.rounds set score = 100 where session_id = $1", [sid]),
    ]
    for sql, args in attempts:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            async with conn.transaction():
                await as_user(conn, uid)
                await conn.execute(sql, *args)


async def test_anon_sees_nothing(conn: asyncpg.Connection[Any]) -> None:
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        async with conn.transaction():
            await as_user(conn, None)
            await conn.fetch("select id from public.problem_variants")


async def test_experiences_cannot_be_self_approved(conn: asyncpg.Connection[Any]) -> None:
    uid = await make_user(conn)
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        async with conn.transaction():
            await as_user(conn, uid)
            await conn.execute(
                "insert into public.experiences (user_id, company, role, approved) values ($1, 'A', 'B', true)", uid
            )
    other = uuid.uuid4()
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        async with conn.transaction():
            await as_user(conn, uid)
            await conn.execute("insert into public.experiences (user_id, company, role) values ($1, 'A', 'B')", other)
