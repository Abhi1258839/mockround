from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Server configuration, read from environment variables (see .env.example)."""

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql://mr:mr@localhost:5432/mockround_test"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    # Only for projects still on the legacy shared-secret (HS256) tokens, and for tests.
    # New Supabase projects sign tokens with asymmetric keys, verified through the public JWKS.
    supabase_jwt_secret: str = ""

    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:3000"
    # Optional regex for extra origins, e.g. Vercel preview URLs.
    cors_origin_regex: str = ""

    content_dir: Path = REPO_ROOT / "content"
    cutoff_standard: int = 60
    cutoff_top: int = 70
    daily_interview_limit: int = 3
    placement_season_start: date | None = None
    max_resume_bytes: int = 5 * 1024 * 1024

    # LLM (Phase 4). Provider-neutral; the default is Google Gemini on its free tier.
    # With no key set, the app still works: problems aren't twisted, the judge returns a labelled
    # placeholder and the interviewer uses scripted lines.
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    llm_model_fast: str = "gemini-3.5-flash-lite"  # interviewer chat
    llm_model_strong: str = "gemini-3.8-flash"  # twists, checker, judge, follow-up grading
    llm_timeout_seconds: float = 60.0
    llm_max_concurrency: int = 3  # free tier has low requests-per-minute limits
    twist_budget_seconds: float = 60.0  # after this the verified variant is served instead
    live_twists: bool = True
    max_chat_turns_per_problem: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    def cutoff(self, difficulty: str) -> int:
        return self.cutoff_top if difficulty == "top" else self.cutoff_standard


@lru_cache
def get_settings() -> Settings:
    return Settings()
