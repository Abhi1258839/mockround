from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, status

from app.auth import User
from app.deps import Config, ContentDep, Db, LlmDep
from app.schemas import (
    ChatRequest,
    ChatResponse,
    CreateSessionRequest,
    HintRequest,
    HintResponse,
    JudgeReview,
    NextRequest,
    ScorecardView,
    SessionView,
    SubmitRequest,
)
from app.services import round1, scorecards, session_manager

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create(
    req: CreateSessionRequest, user: User, db: Db, settings: Config, content: ContentDep, llm: LlmDep
) -> SessionView:
    twists = llm is not None and settings.live_twists
    sid = await session_manager.create_session(db, settings, content, user.id, user.name, req, twists)
    round1.start_preparing(db, llm, settings, sid)
    return await session_manager.get_session_view(db, settings, content, user.id, sid)


@router.get("/{session_id}")
async def get(session_id: UUID, user: User, db: Db, settings: Config, content: ContentDep) -> SessionView:
    return await session_manager.get_session_view(db, settings, content, user.id, session_id)


@router.post("/{session_id}/hint")
async def hint(session_id: UUID, req: HintRequest, user: User, db: Db) -> HintResponse:
    return await session_manager.take_hint(db, user.id, session_id, req.problem_index)


@router.post("/{session_id}/submit")
async def submit(session_id: UUID, req: SubmitRequest, user: User, db: Db, llm: LlmDep) -> JudgeReview:
    return await session_manager.submit_code(db, llm, user.id, session_id, req)


@router.post("/{session_id}/chat")
async def chat(session_id: UUID, req: ChatRequest, user: User, db: Db, settings: Config, llm: LlmDep) -> ChatResponse:
    return await session_manager.chat(db, llm, settings, user.id, session_id, req)


@router.post("/{session_id}/next")
async def next_step(
    session_id: UUID, req: NextRequest, user: User, db: Db, settings: Config, content: ContentDep, llm: LlmDep
) -> SessionView:
    await session_manager.advance(db, settings, content, user.id, session_id, req, llm)
    return await session_manager.get_session_view(db, settings, content, user.id, session_id)


@router.get("/{session_id}/scorecard")
async def scorecard(session_id: UUID, user: User, db: Db, content: ContentDep) -> ScorecardView:
    return await scorecards.get_scorecard(db, content, user.id, session_id)
