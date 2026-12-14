from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from app.db.pool import Database
from app.schemas import CreateExperienceRequest, ExperienceView


def _view(r: Any) -> ExperienceView:
    return ExperienceView(
        id=r["id"],
        company=r["company"],
        role=r["role"],
        month=r["month"].strftime("%b %Y") if r["month"] else "",
        on_campus=bool(r["on_campus"]),
        rounds=r["rounds_summary"] or "",
        topics=list(r["topics"] or []),
        approved=bool(r["approved"]),
    )


async def list_experiences(db: Database, user_id: UUID) -> list[ExperienceView]:
    # RLS returns approved experiences plus this user's own pending ones.
    async with db.as_user(user_id) as conn:
        rows = await conn.fetch(
            "select * from public.experiences order by month desc nulls last, created_at desc limit 100"
        )
    return [_view(r) for r in rows]


async def add_experience(db: Database, user_id: UUID, req: CreateExperienceRequest) -> ExperienceView:
    year, month = (int(x) for x in req.month.split("-"))
    async with db.service() as conn:
        await conn.execute("insert into public.profiles (id) values ($1) on conflict (id) do nothing", user_id)
    # Inserted as the user: RLS guarantees user_id is theirs and approved stays false (moderation, Phase 7).
    async with db.as_user(user_id) as conn:
        row = await conn.fetchrow(
            "insert into public.experiences (user_id, company, role, month, on_campus, rounds_summary, topics, notes) "
            "values ($1,$2,$3,$4,$5,$6,$7,$8) returning *",
            user_id,
            req.company.strip(),
            req.role.strip(),
            date(year, month, 1),
            req.on_campus,
            req.rounds.strip(),
            [t.strip() for t in req.topics if t.strip()],
            req.notes.strip(),
        )
    return _view(row)
