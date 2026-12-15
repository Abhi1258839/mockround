from __future__ import annotations

from fastapi import APIRouter

from app.auth import User
from app.deps import ContentDep, Db
from app.schemas import CollegeOption, Profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
async def get_profile(user: User, db: Db, content: ContentDep) -> Profile:
    async with db.as_user(user.id) as conn:
        row = await conn.fetchrow("select name, college from public.profiles where id = $1", user.id)
    return _profile(content, row["name"] if row else user.name, row["college"] if row else None)


def _profile(content: ContentDep, name: str | None, college: str | None) -> Profile:
    c = content.college(college)
    listed = c is not None and any(x.name == c.name for x in content.colleges)
    return Profile(name=name, college=c.name if c else None, college_tier=c.tier if c else None, college_listed=listed)


@router.get("/colleges")
async def colleges(user: User, content: ContentDep) -> list[CollegeOption]:
    """The pick-list: name, tier and NIRF rank. Anything else is entered as 'Other' (private tier)."""
    return [CollegeOption(name=c.name, tier=c.tier, nirf_rank=c.nirf_rank) for c in content.colleges]


@router.put("")
async def update_profile(body: Profile, user: User, db: Db, content: ContentDep) -> Profile:
    """College sets the Round 3 comparison groups and the college factor (see docs/DECISIONS.md)."""
    c = content.college(body.college)
    college = c.name if c else None
    async with db.service() as conn:
        await conn.execute(
            "insert into public.profiles (id, name, college) values ($1, $2, $3) "
            "on conflict (id) do update set college = excluded.college",
            user.id,
            user.name,
            college,
        )
    return _profile(content, user.name, college)
