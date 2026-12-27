from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import Field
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

    # LLM (Phase 4). Provider-neutral: "ollama" (default since 15 Dec 2026) or "gemini".
    # With no key set, the app still works: problems aren't twisted, the judge returns a labelled
    # placeholder and the interviewer uses scripted lines.
    llm_provider: str = "ollama"
    ollama_api_key: str = ""
    ollama_base_url: str = "https://ollama.com"  # or a self-hosted server, e.g. http://localhost:11434
    # For a model on your own computer (see docs/local-ollama.md). Leave as is for Ollama Cloud.
    ollama_num_ctx: int = 0  # e.g. 16384; 0 = the server's default
    ollama_think: str = ""  # e.g. "false" to skip a model's reasoning step for faster replies
    ollama_json_schema: bool = False  # force the exact JSON shape (helps small models)
    gemini_api_key: str = ""
    # Empty = the provider's default (ollama: gpt-oss:20b / gpt-oss:120b; see app/ai/llm.py).
    llm_model_fast: str = ""  # interviewer chat
    llm_model_strong: str = ""  # twists, checker, judge, follow-up grading
    llm_timeout_seconds: float = 60.0
    llm_max_concurrency: int = 3  # free tier has low requests-per-minute limits
    twist_budget_seconds: float = 60.0  # after this the verified variant is served instead
    live_twists: bool = True
    # Off: twists only change the story, and are always checked against the verified original solution.
    # A 4B model got a rule change wrong and its check missed it (docs/DECISIONS.md, 27 Dec 2026).
    twist_rule_changes: bool = False
    # Runs submitted code in a WebAssembly sandbox (api/runner; needs Node 22+ and `npm ci` there).
    # Empty = off, and the AI reads the code instead. Compiling C++ needs about 500 MB of free memory.
    code_runner_languages: str = "cpp,python,javascript"
    code_runner_node: str = "node"  # not NODE_PATH, which Node itself uses for something else
    code_case_ms: int = 3000
    code_run_seconds: float = 60.0
    max_chat_turns_per_problem: int = 30

    # Phase 5: rounds 2 and 3.
    llm_model_embed: str = "gemini-embedding-001"  # Gemini embeddings for the Round 3 comparison
    ollama_embed_model: str = ""  # set (e.g. embeddinggemma) to embed on an Ollama server instead
    embed_dimensions: int = 768
    fundamentals_minutes: int = 15
    fundamentals_topic_seconds: int = 180  # move on after ~3 min on one topic
    resume_minutes: int = 10
    resume_claim_seconds: int = 150  # move on after ~2.5 min on one claim
    # The relative half of the Round 3 score stays hidden until this many other interviews of the
    # same role have been judged; until then Round 3 = the absolute (rubric) score.
    resume_compare_min_interviews: int = 50
    # Store judged claims for the comparison. Turn off when testing against the live database with a
    # different model, so test scores and vectors don't mix with real ones.
    resume_compare_store: bool = True
    resume_compare_neighbours: int = 20
    resume_college_min_peers: int = 5
    # Share of the Round 3 score that comes from the student's college (tier + NIRF rank), set by the
    # owner on 15 Dec 2026. 0 turns it off. Shown on the scorecard as its own line.
    resume_college_weight: float = Field(default=0.15, ge=0.0, le=0.3)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    def cutoff(self, difficulty: str) -> int:
        return self.cutoff_top if difficulty == "top" else self.cutoff_standard


@lru_cache
def get_settings() -> Settings:
    return Settings()
