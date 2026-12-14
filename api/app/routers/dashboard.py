from __future__ import annotations

from fastapi import APIRouter

from app.auth import User
from app.deps import Config, ContentDep, Db
from app.schemas import HomeView, PatternProgress, ProgressView, RoleView, SubjectProgress
from app.services import dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/home")
async def home(user: User, db: Db, settings: Config, content: ContentDep) -> HomeView:
    return await dashboard.home(db, settings, content, user.id, user.name)


@router.get("/progress")
async def progress(user: User, db: Db, content: ContentDep) -> ProgressView:
    return await dashboard.progress(db, content, user.id)


@router.get("/practice/patterns")
async def patterns(user: User, db: Db) -> list[PatternProgress]:
    return await dashboard.practice_patterns(db, user.id)


@router.get("/practice/topics")
async def topics(user: User, db: Db, content: ContentDep) -> list[SubjectProgress]:
    return await dashboard.practice_topics(db, content, user.id)


@router.get("/roles")
async def roles(content: ContentDep) -> list[RoleView]:
    """Public: the roles offered in Setup."""
    return [RoleView(id=r.id, label=r.label) for r in content.roles.values()]
