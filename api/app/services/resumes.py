from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from uuid import UUID

import httpx

from app.db.pool import Database
from app.schemas import ResumeInfo
from app.services.session_manager import SessionError
from app.services.storage import Storage

BUCKET = "resumes"
log = logging.getLogger(__name__)


async def upload_resume(
    db: Database, storage: Storage, user_id: UUID, name: str | None, file_name: str, data: bytes, max_bytes: int
) -> ResumeInfo:
    if len(data) > max_bytes:
        raise SessionError(413, f"The PDF must be under {max_bytes // (1024 * 1024)} MB.")
    if not data.startswith(b"%PDF"):
        raise SessionError(400, "That file isn't a PDF.")
    path = f"{user_id}/{uuid.uuid4()}.pdf"
    try:
        await storage.upload(BUCKET, path, data, "application/pdf")
    except (httpx.HTTPError, RuntimeError) as e:
        log.exception("resume upload failed")
        raise SessionError(502, "Couldn't store your resume right now. Try again in a minute.") from e
    safe_name = (file_name or "resume.pdf").replace("/", "_")[-120:]
    async with db.service() as conn:
        await conn.execute(
            "insert into public.profiles (id, name) values ($1, $2) on conflict (id) do nothing", user_id, name
        )
        row = await conn.fetchrow(
            "insert into public.resumes (user_id, storage_path, file_name) values ($1,$2,$3) "
            "returning id, file_name, created_at, parsed",
            user_id,
            path,
            safe_name,
        )
    assert row is not None
    # Parsing (PDF -> text -> LLM -> projects/skills) is a worker job in Phase 5.
    return ResumeInfo(id=row["id"], file_name=row["file_name"], uploaded_days_ago=0, parsed=False)


async def latest_resume(db: Database, user_id: UUID) -> ResumeInfo | None:
    async with db.as_user(user_id) as conn:
        row = await conn.fetchrow(
            "select id, file_name, created_at, parsed from public.resumes where user_id = $1 "
            "order by created_at desc limit 1",
            user_id,
        )
    if row is None:
        return None
    days = (datetime.now(UTC) - row["created_at"]).days
    return ResumeInfo(
        id=row["id"],
        file_name=row["file_name"] or "Resume.pdf",
        uploaded_days_ago=max(0, days),
        parsed=row["parsed"] is not None,
    )
