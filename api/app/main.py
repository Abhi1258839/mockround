from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.ai.llm import make_embedder, make_llm
from app.config import get_settings
from app.content import get_content
from app.db.pool import Database
from app.routers import dashboard, experiences, profile, resume, sessions
from app.services.code_runner import make_runner
from app.services.errors import SessionError
from app.services.storage import SupabaseStorage

logging.basicConfig(level=logging.INFO, format='{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
log = logging.getLogger("mockround")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    get_content()  # fail fast if /content is missing or malformed
    if not hasattr(app.state, "db"):
        app.state.db = Database(settings.database_url)
        await app.state.db.connect()
    if not hasattr(app.state, "llm"):
        app.state.llm = make_llm(settings)
        log.info("llm provider=%s enabled=%s", settings.llm_provider, app.state.llm is not None)
    if not hasattr(app.state, "embedder"):
        app.state.embedder = make_embedder(settings)
    if not hasattr(app.state, "runner"):
        app.state.runner = make_runner(settings)
    if not hasattr(app.state, "storage"):
        app.state.storage = SupabaseStorage(settings)
    yield
    await app.state.db.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="MockRound API", version="0.4.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex or None,
        allow_credentials=False,  # we send the token in a header, not cookies
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    @app.exception_handler(SessionError)
    async def session_error(_: Request, exc: SessionError) -> JSONResponse:
        return JSONResponse({"detail": exc.message}, status_code=exc.status)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    for r in (sessions.router, dashboard.router, resume.router, experiences.router, profile.router):
        app.include_router(r)
    return app


app = create_app()
