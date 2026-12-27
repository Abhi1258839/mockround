from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.ai.llm import LLM, Embedder
from app.config import Settings, get_settings
from app.content import Content, get_content
from app.db.pool import Database
from app.services.code_runner import CodeRunner
from app.services.storage import Storage


def get_db(request: Request) -> Database:
    db: Database = request.app.state.db
    return db


def get_storage(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


def get_llm(request: Request) -> LLM | None:
    llm: LLM | None = getattr(request.app.state, "llm", None)
    return llm


def get_embedder(request: Request) -> Embedder | None:
    emb: Embedder | None = getattr(request.app.state, "embedder", None)
    return emb


def get_runner(request: Request) -> CodeRunner | None:
    runner: CodeRunner | None = getattr(request.app.state, "runner", None)
    return runner


Db = Annotated[Database, Depends(get_db)]
Store = Annotated[Storage, Depends(get_storage)]
Config = Annotated[Settings, Depends(get_settings)]
ContentDep = Annotated[Content, Depends(get_content)]
LlmDep = Annotated[LLM | None, Depends(get_llm)]
EmbedDep = Annotated[Embedder | None, Depends(get_embedder)]
RunnerDep = Annotated[CodeRunner | None, Depends(get_runner)]
