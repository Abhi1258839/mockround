from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, UploadFile, status

from app.auth import User
from app.deps import Config, Db, LlmDep, Store
from app.schemas import ResumeContent, ResumeInfo
from app.services import resumes

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload(file: UploadFile, user: User, db: Db, storage: Store, settings: Config, llm: LlmDep) -> ResumeInfo:
    data = await file.read(settings.max_resume_bytes + 1)
    return await resumes.upload_resume(
        db, storage, llm, user.id, user.name, file.filename or "resume.pdf", data, settings.max_resume_bytes
    )


@router.get("/latest")
async def latest(user: User, db: Db) -> ResumeInfo | None:
    return await resumes.latest_resume(db, user.id)


@router.put("/{resume_id}")
async def save(resume_id: UUID, body: ResumeContent, user: User, db: Db) -> ResumeInfo:
    """Save the student's corrections to the parsed resume."""
    return await resumes.save_content(db, user.id, resume_id, body)


@router.post("/{resume_id}/parse")
async def parse_again(resume_id: UUID, user: User, db: Db, storage: Store, llm: LlmDep) -> ResumeInfo:
    return await resumes.reparse(db, storage, llm, user.id, resume_id)
