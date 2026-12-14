from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any
from uuid import UUID

import asyncpg
from asyncpg.pool import PoolConnectionProxy

if TYPE_CHECKING:
    Conn = PoolConnectionProxy[Any]
else:
    Conn = PoolConnectionProxy


async def _init_connection(conn: asyncpg.Connection[Any]) -> None:
    for typ in ("json", "jsonb"):
        await conn.set_type_codec(typ, encoder=json.dumps, decoder=json.loads, schema="pg_catalog")


class Database:
    """A small wrapper around an asyncpg pool.

    Two kinds of transaction:
    - ``as_user(uid)``: switches to Supabase's ``authenticated`` role and sets the JWT claims,
      so Row Level Security applies exactly as it would for the browser. Used for reads of
      a user's own data (defence in depth: a missing WHERE can't leak another user's rows).
    - ``service()``: the API's own privileged connection. Used for writes of scored data,
      which RLS deliberately doesn't allow from the browser, and for server-only columns.
    """

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self._pool: asyncpg.Pool[Any] | None = None

    async def connect(self) -> None:
        # statement_cache_size=0 keeps us compatible with Supabase's pooler (Supavisor).
        self._pool = await asyncpg.create_pool(
            self.dsn, min_size=1, max_size=10, statement_cache_size=0, init=_init_connection
        )

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    @property
    def pool(self) -> asyncpg.Pool[Any]:
        if self._pool is None:
            raise RuntimeError("Database is not connected")
        return self._pool

    @asynccontextmanager
    async def service(self) -> AsyncIterator[Conn]:
        async with self.pool.acquire() as conn, conn.transaction():
            yield conn

    @asynccontextmanager
    async def as_user(self, user_id: UUID) -> AsyncIterator[Conn]:
        claims = json.dumps({"sub": str(user_id), "role": "authenticated"})
        async with self.pool.acquire() as conn, conn.transaction():
            await conn.execute("select set_config('request.jwt.claims', $1, true)", claims)
            await conn.execute("set local role authenticated")
            yield conn
