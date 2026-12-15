"""Resume upload, parsing (PDF -> text -> Gemini -> projects/skills/claims) and the correction screen.

Parsing runs as a background task after upload (Phase 5 keeps it in the API process like the Phase 4
twists; a Celery worker is the scale-up path). The student checks and corrects the result before the
interview; Round 3 uses the corrected version.
"""

from __future__ import annotations

import asyncio
import io
import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.ai import resume_ai
from app.ai.llm import LLM, LLMError
from app.content import get_content
from app.db.pool import Database
from app.schemas import ResumeContent, ResumeInfo
from app.services.errors import SessionError
from app.services.storage import Storage

BUCKET = "resumes"
MIN_TEXT_CHARS = 150
STALE_PENDING_SECONDS = 180
log = logging.getLogger(__name__)
_tasks: set[asyncio.Task[None]] = set()


def pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join((page.extract_text() or "") for page in reader.pages[:6]).strip()


async def upload_resume(
    db: Database,
    storage: Storage,
    llm: LLM | None,
    user_id: UUID,
    name: str | None,
    file_name: str,
    data: bytes,
    max_bytes: int,
) -> ResumeInfo:
    if len(data) > max_bytes:
        raise SessionError(413, f"The PDF must be under {max_bytes // (1024 * 1024)} MB.")
    if not data.startswith(b"%PDF"):
        raise SessionError(400, "That file isn't a PDF.")
    path = f"{user_id}/{uuid.uuid4()}.pdf"
    try:
        await storage.upload(BUCKET, path, data, "application/pdf")
    except (httpx.HTTPError, RuntimeError):
        # Keeping the PDF file is only needed for "read it again"; parsing uses the bytes we already have,
        # so a storage problem must not block the student.
        log.exception("resume file storage failed; parsing from the uploaded bytes anyway")
    safe_name = (file_name or "resume.pdf").replace("/", "_")[-120:]
    async with db.service() as conn:
        await conn.execute(
            "insert into public.profiles (id, name) values ($1, $2) on conflict (id) do nothing", user_id, name
        )
        rid = await conn.fetchval(
            "insert into public.resumes (user_id, storage_path, file_name, parse_status, parse_started_at) "
            "values ($1,$2,$3,'pending',now()) returning id",
            user_id,
            path,
            safe_name,
        )
    start_parsing(db, llm, rid, data)
    info = await latest_resume(db, user_id)
    assert info is not None
    return info


def start_parsing(db: Database, llm: LLM | None, resume_id: UUID, data: bytes) -> None:
    task = asyncio.create_task(parse_and_save(db, llm, resume_id, data))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def parse_and_save(db: Database, llm: LLM | None, resume_id: UUID, data: bytes) -> None:
    parsed: dict[str, Any] | None = None
    error: str | None = None
    try:
        text = await asyncio.to_thread(pdf_text, data)
        if len(text) < MIN_TEXT_CHARS:
            error = "We couldn't read text from this PDF (it may be a scanned image). Fill in your projects below."
        elif llm is None:
            error = "Automatic reading needs the server's AI key. Fill in your projects below."
        else:
            parsed = await resume_ai.parse_resume(llm, text)
            # Match the college to the NIRF list ("IIT Bombay" -> "Indian Institute of Technology Bombay").
            c = get_content().college(parsed.get("college"))
            parsed["college"] = c.name if c else None
            if not parsed["projects"] and not parsed["skills"]:
                error = "We couldn't find projects or skills in this PDF. Fill them in below."
                parsed = None
    except PyPdfError:
        error = "This PDF couldn't be opened. Try exporting it again, or fill in your projects below."
    except LLMError as e:
        error = e.user_message
    except Exception:
        log.exception("resume parsing crashed resume=%s", resume_id)
        error = "Reading your resume failed. Try again, or fill in your projects below."
    async with db.service() as conn:
        await conn.execute(
            "update public.resumes set parsed = coalesce($2, parsed), parse_status = $3, parse_error = $4 where id = $1",
            resume_id,
            parsed,
            "done" if parsed is not None else "failed",
            error,
        )
        if parsed and parsed.get("college"):
            # Pre-fill the profile's college if the student hasn't set one; they confirm it on the check screen.
            await conn.execute(
                "update public.profiles set college = $2 where id = "
                "(select user_id from public.resumes where id = $1) and coalesce(college, '') = ''",
                resume_id,
                parsed["college"],
            )


async def reparse(db: Database, storage: Storage, llm: LLM | None, user_id: UUID, resume_id: UUID) -> ResumeInfo:
    async with db.service() as conn:
        path = await conn.fetchval(
            "select storage_path from public.resumes where id = $1 and user_id = $2", resume_id, user_id
        )
        if path is None:
            raise SessionError(404, "Resume not found")
        await conn.execute(
            "update public.resumes set parse_status = 'pending', parse_error = null, parse_started_at = now() "
            "where id = $1",
            resume_id,
        )
    try:
        data = await storage.download(BUCKET, path)
    except (httpx.HTTPError, RuntimeError) as e:
        raise SessionError(502, "Couldn't read your stored resume. Upload it again.") from e
    start_parsing(db, llm, resume_id, data)
    info = await latest_resume(db, user_id)
    assert info is not None
    return info


async def save_content(db: Database, user_id: UUID, resume_id: UUID, content: ResumeContent) -> ResumeInfo:
    """The student's corrected version. Ids are kept stable so Round 3 can highlight the claim."""
    taken: set[str] = set()
    doc = {
        "projects": [
            {
                **p.model_dump(),
                "id": resume_ai.slug(p.id or p.name, taken),
                "name": p.name.strip()[:120],
                "summary": resume_ai.scrub(p.summary)[:300],
                "ownership": resume_ai.scrub(p.ownership)[:300],
                "stack": [s.strip()[:40] for s in p.stack if s.strip()][:12],
            }
            for p in content.projects
            if p.name.strip()
        ],
        "skills": [s.strip()[:40] for s in content.skills if s.strip()],
        "experience": [e.model_dump() for e in content.experience],
        "college": content.college,
    }
    async with db.service() as conn:
        done = await conn.execute(
            "update public.resumes set parsed = $3, confirmed = true, parse_status = 'done', parse_error = null "
            "where id = $1 and user_id = $2",
            resume_id,
            user_id,
            doc,
        )
    if done.endswith(" 0"):
        raise SessionError(404, "Resume not found")
    info = await latest_resume(db, user_id)
    assert info is not None
    return info


async def latest_resume(db: Database, user_id: UUID) -> ResumeInfo | None:
    async with db.as_user(user_id) as conn:
        row = await conn.fetchrow(
            "select id, file_name, created_at, parsed, parse_status, parse_error, parse_started_at, confirmed "
            "from public.resumes where user_id = $1 order by created_at desc limit 1",
            user_id,
        )
    if row is None:
        return None
    status = row["parse_status"] or ("done" if row["parsed"] else "none")
    error = row["parse_error"]
    started = row["parse_started_at"]
    if status == "pending" and started and (datetime.now(UTC) - started).total_seconds() > STALE_PENDING_SECONDS:
        status, error = "failed", "Reading your resume took too long. Try again, or fill in your projects below."
    content = None
    if row["parsed"]:
        content = ResumeContent.model_validate(
            {**row["parsed"], "projects": [{"summary": "", **p} for p in row["parsed"].get("projects", [])]}
        )
    return ResumeInfo(
        id=row["id"],
        file_name=row["file_name"] or "Resume.pdf",
        uploaded_days_ago=max(0, (datetime.now(UTC) - row["created_at"]).days),
        parsed=row["parsed"] is not None,
        parse_status=status,
        parse_error=error,
        confirmed=bool(row["confirmed"]),
        content=content,
    )
