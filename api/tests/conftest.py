"""Test setup.

Pure tests need nothing. API and RLS tests need a Postgres server: they create a fresh database,
apply supabase/tests/supabase_shim.sql (the bits of Supabase we rely on), the migrations and
seed.sql, exactly as you would on Supabase. Set TEST_DATABASE_ADMIN_URL to point at your server.
Those tests are skipped when no server is reachable.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import jwt
import pytest

from app.config import Settings, get_settings

ROOT = Path(__file__).resolve().parents[2]
ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL", "postgresql://mr:mr@localhost:5432/postgres")
TEST_DB = "mockround_pytest"
JWT_SECRET = "test-secret-at-least-32-characters-long!!"


def sql_files() -> list[Path]:
    return [
        ROOT / "supabase/tests/supabase_shim.sql",
        *sorted((ROOT / "supabase/migrations").glob("*.sql")),
        ROOT / "supabase/seed.sql",
    ]


@pytest.fixture(scope="session")
async def database_url() -> AsyncIterator[str]:
    try:
        admin = await asyncpg.connect(ADMIN_URL, timeout=3)
    except (OSError, asyncpg.PostgresError) as e:
        pytest.skip(f"No Postgres for integration tests ({e})")
    await admin.execute(f"drop database if exists {TEST_DB} with (force)")
    await admin.execute(f"create database {TEST_DB}")
    await admin.close()
    url = ADMIN_URL.rsplit("/", 1)[0] + "/" + TEST_DB
    conn = await asyncpg.connect(url)
    for f in sql_files():
        await conn.execute(f.read_text())
    await conn.close()
    yield url


class FakeStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> None:
        self.files[f"{bucket}/{path}"] = data


@pytest.fixture(scope="session")
async def app_client(database_url: str) -> AsyncIterator[tuple[httpx.AsyncClient, FakeStorage]]:
    os.environ["DATABASE_URL"] = database_url
    os.environ["SUPABASE_JWT_SECRET"] = JWT_SECRET
    get_settings.cache_clear()
    from app.db.pool import Database
    from app.main import create_app

    app = create_app()
    db = Database(database_url)
    await db.connect()
    storage = FakeStorage()
    app.state.db = db
    app.state.storage = storage
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client, storage
    await db.close()


@pytest.fixture
def settings() -> Settings:
    return get_settings()


def make_token(user_id: uuid.UUID, secret: str = JWT_SECRET, exp_in: int = 3600, **extra: Any) -> str:
    now = int(time.time())
    claims = {
        "sub": str(user_id),
        "aud": "authenticated",
        "role": "authenticated",
        "iat": now,
        "exp": now + exp_in,
        "email": f"{user_id.hex[:6]}@example.com",
        "user_metadata": {"full_name": "Priya Sharma"},
        **extra,
    }
    return jwt.encode(claims, secret, algorithm="HS256")


@pytest.fixture
async def new_user(database_url: str) -> Callable[..., Any]:
    """Creates an auth user (the profile is made by the signup trigger) and returns (id, headers)."""

    async def make(name: str = "Priya Sharma") -> tuple[uuid.UUID, dict[str, str]]:
        uid = uuid.uuid4()
        conn = await asyncpg.connect(database_url)
        await conn.execute(
            "insert into auth.users (id, email, raw_user_meta_data) values ($1, $2, $3::jsonb)",
            uid,
            f"{uid.hex[:6]}@example.com",
            json.dumps({"full_name": name}),
        )
        await conn.close()
        return uid, {"Authorization": f"Bearer {make_token(uid)}"}

    return make
