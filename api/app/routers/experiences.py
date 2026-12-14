from __future__ import annotations

from fastapi import APIRouter, status

from app.auth import User
from app.deps import Db
from app.schemas import CreateExperienceRequest, ExperienceView
from app.services import experiences

router = APIRouter(prefix="/experiences", tags=["experiences"])


@router.get("")
async def list_all(user: User, db: Db) -> list[ExperienceView]:
    return await experiences.list_experiences(db, user.id)


@router.post("", status_code=status.HTTP_201_CREATED)
async def add(req: CreateExperienceRequest, user: User, db: Db) -> ExperienceView:
    return await experiences.add_experience(db, user.id, req)
