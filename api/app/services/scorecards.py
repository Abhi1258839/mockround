from __future__ import annotations

from uuid import UUID

from app.content import Content
from app.db.pool import Database
from app.schemas import LinkItem, Moment, RoundScore, ScorecardView
from app.services.session_manager import SessionError


async def get_scorecard(db: Database, content: Content, user_id: UUID, session_id: UUID) -> ScorecardView:
    async with db.as_user(user_id) as conn:
        sess = await conn.fetchrow(
            "select * from public.interview_sessions where id = $1 and user_id = $2", session_id, user_id
        )
        if sess is None:
            raise SessionError(404, "Interview not found")
        card = await conn.fetchrow("select * from public.scorecards where session_id = $1", session_id)
    role = content.role(sess["role"])
    base = ScorecardView(
        session_id=session_id,
        status="pending",
        date=sess["started_at"],
        role_label=role.label if role else sess["role"],
        difficulty=sess["difficulty"],
        practice_mode=sess["practice_mode"],
    )
    if card is None:
        return base
    base.status = "ready"
    base.overall = float(card["overall"])
    base.verdict = card["verdict"]
    base.per_round = {k: RoundScore.model_validate(v) for k, v in (card["per_round"] or {}).items()}
    base.strengths = list(card["strengths"] or [])
    base.fixes = [LinkItem.model_validate(f) for f in (card["fixes"] or [])]
    base.moments = [Moment.model_validate(m) for m in (card["moments"] or [])]
    return base
