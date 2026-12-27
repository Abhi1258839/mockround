from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, status

from app.auth import User
from app.deps import Config, ContentDep, Db, EmbedDep, LlmDep, RunnerDep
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
    TalkRequest,
    VoiceTiming,
)
from app.services import round1, round2, round3, scorecards, session_manager
from app.services.errors import SessionError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create(
    req: CreateSessionRequest,
    user: User,
    db: Db,
    settings: Config,
    content: ContentDep,
    llm: LlmDep,
    runner: RunnerDep,
) -> SessionView:
    twists = llm is not None and settings.live_twists
    sid = await session_manager.create_session(db, settings, content, user.id, user.name, req, twists)
    round1.start_preparing(db, llm, settings, sid, runner)
    return await session_manager.get_session_view(db, settings, content, user.id, sid)


@router.get("/{session_id}")
async def get(session_id: UUID, user: User, db: Db, settings: Config, content: ContentDep) -> SessionView:
    return await session_manager.get_session_view(db, settings, content, user.id, session_id)


@router.post("/{session_id}/hint")
async def hint(session_id: UUID, req: HintRequest, user: User, db: Db) -> HintResponse:
    return await session_manager.take_hint(db, user.id, session_id, req.problem_index)


@router.post("/{session_id}/submit")
async def submit(
    session_id: UUID, req: SubmitRequest, user: User, db: Db, llm: LlmDep, runner: RunnerDep
) -> JudgeReview:
    return await session_manager.submit_code(db, llm, user.id, session_id, req, runner)


@router.post("/{session_id}/chat")
async def chat(session_id: UUID, req: ChatRequest, user: User, db: Db, settings: Config, llm: LlmDep) -> ChatResponse:
    return await session_manager.chat(db, llm, settings, user.id, session_id, req)


@router.post("/{session_id}/next")
async def next_step(
    session_id: UUID,
    req: NextRequest,
    user: User,
    db: Db,
    settings: Config,
    content: ContentDep,
    llm: LlmDep,
    embedder: EmbedDep,
) -> SessionView:
    await session_manager.advance(db, settings, content, user.id, session_id, req, llm, embedder)
    return await session_manager.get_session_view(db, settings, content, user.id, session_id)


@router.post("/{session_id}/talk")
async def talk(
    session_id: UUID,
    req: TalkRequest,
    user: User,
    db: Db,
    settings: Config,
    content: ContentDep,
    llm: LlmDep,
    embedder: EmbedDep,
) -> SessionView:
    """Rounds 2 and 3: open the round, answer, skip a topic, or end on time-up. Returns the new state."""
    current = await session_manager.current_round(db, user.id, session_id)
    if current == "fundamentals":
        await round2.talk(db, llm, settings, content, user.id, session_id, req)
    elif current == "resume":
        await round3.talk(db, llm, embedder, settings, user.id, session_id, req)
    else:
        raise SessionError(409, "Rounds 2 and 3 only.")
    return await session_manager.get_session_view(db, settings, content, user.id, session_id)


@router.post("/{session_id}/voice-timing")
async def voice_timing(session_id: UUID, req: VoiceTiming, user: User, db: Db) -> dict[str, bool]:
    """How long the student waited for a spoken reply. Logged only; the target is total < 1.8 s at p95."""
    await session_manager.check_owner(db, user.id, session_id)
    log.info(
        "voice_turn session=%s pause_ms=%d reply_ms=%d voice_ms=%d total_ms=%d",
        session_id,
        req.pause_ms,
        req.reply_ms,
        req.voice_ms,
        req.total_ms,
    )
    return {"ok": True}


@router.get("/{session_id}/scorecard")
async def scorecard(session_id: UUID, user: User, db: Db, content: ContentDep) -> ScorecardView:
    return await scorecards.get_scorecard(db, content, user.id, session_id)
