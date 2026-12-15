from __future__ import annotations

from fastapi import APIRouter

from app.auth import User
from app.deps import Db
from app.schemas import Profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
async def get_profile(user: User, db: Db) -> Profile:
    async with db.as_user(user.id) as conn:
        row = await conn.fetchrow("select name, college from public.profiles where id = $1", user.id)
    return Profile(name=row["name"] if row else user.name, college=row["college"] if row else None)


@router.put("")
async def update_profile(body: Profile, user: User, db: Db) -> Profile:
    """College is used only to compare Round 3 answers with students from the same college."""
    college = " ".join((body.college or "").split()) or None
    async with db.service() as conn:
        await conn.execute(
            "insert into public.profiles (id, name, college) values ($1, $2, $3) "
            "on conflict (id) do update set college = excluded.college",
            user.id,
            user.name,
            college,
        )
    return Profile(name=user.name, college=college)
