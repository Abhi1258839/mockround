from __future__ import annotations

from fastapi import APIRouter, UploadFile, status

from app.auth import User
from app.deps import Config, Db, Store
from app.schemas import ResumeInfo
from app.services import resumes

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload(file: UploadFile, user: User, db: Db, storage: Store, settings: Config) -> ResumeInfo:
    data = await file.read(settings.max_resume_bytes + 1)
    return await resumes.upload_resume(
        db, storage, user.id, user.name, file.filename or "resume.pdf", data, settings.max_resume_bytes
    )


@router.get("/latest")
async def latest(user: User, db: Db) -> ResumeInfo | None:
    return await resumes.latest_resume(db, user.id)
