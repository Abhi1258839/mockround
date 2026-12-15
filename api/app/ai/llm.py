"""Provider-neutral LLM wrapper (CLAUDE.md 2, 16).

Everything in the app calls ``LLM.json(...)``: a system prompt, a user prompt, a Pydantic model for
the answer, and a tier ("fast" for conversation, "strong" for twists and judging). The answer is
always JSON validated by Pydantic; one repair attempt is made if the model returns bad JSON.

The default provider is Google Gemini over its REST API (no SDK dependency, just httpx), designed
for the free tier: few calls per turn, a small concurrency cap, and retries with backoff that honour
the server's ``retryDelay`` on 429. A daily quota error is not retried (it won't recover until
midnight Pacific time).
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings

log = logging.getLogger("mockround.llm")
Tier = Literal["fast", "strong"]
T = TypeVar("T", bound=BaseModel)
PROMPTS = Path(__file__).resolve().parent / "prompts"


class LLMError(Exception):
    """The LLM call failed after retries. ``user_message`` is safe to show the student."""

    def __init__(
        self, message: str, user_message: str = "The AI is busy right now. Wait a minute and try again."
    ) -> None:
        super().__init__(message)
        self.user_message = user_message


class LLMQuotaError(LLMError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            "Today's free AI quota is used up. It resets at midnight US Pacific time (1:30 PM in India).",
        )


def prompt(name: str) -> str:
    """Prompts are versioned files in app/ai/prompts (e.g. ``judge_code.v1``)."""
    return (PROMPTS / f"{name}.md").read_text()


class LLM(Protocol):
    async def json(self, system: str, user: str, schema: type[T], tier: Tier, temperature: float = 0.2) -> T: ...


@dataclass
class Usage:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0


def _extract_json(text: str) -> str:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    start = min((i for i in (text.find("{"), text.find("[")) if i >= 0), default=0)
    return text[start:]


@dataclass
class GeminiLLM:
    api_key: str
    model_fast: str
    model_strong: str
    timeout: float = 60.0
    max_concurrency: int = 3
    max_attempts: int = 4
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    transport: httpx.AsyncBaseTransport | None = None
    usage: Usage = field(default_factory=Usage)

    def __post_init__(self) -> None:
        self._sem = asyncio.Semaphore(self.max_concurrency)

    async def _generate(self, model: str, system: str, contents: list[dict[str, Any]], temperature: float) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
        }
        url = f"{self.base_url}/models/{model}:generateContent"
        headers = {"x-goog-api-key": self.api_key}
        last = ""
        async with self._sem, httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(self.max_attempts):
                t0 = time.monotonic()
                try:
                    r = await client.post(url, json=body, headers=headers)
                except httpx.HTTPError as e:
                    last = f"network: {e!r}"
                    await asyncio.sleep(self._backoff(attempt, None))
                    continue
                if r.status_code == 200:
                    data = r.json()
                    meta = data.get("usageMetadata", {})
                    self.usage.calls += 1
                    self.usage.tokens_in += int(meta.get("promptTokenCount", 0))
                    self.usage.tokens_out += int(meta.get("candidatesTokenCount", 0))
                    log.info(
                        "llm call model=%s ms=%d in=%s out=%s",
                        model,
                        (time.monotonic() - t0) * 1000,
                        meta.get("promptTokenCount"),
                        meta.get("candidatesTokenCount"),
                    )
                    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    if text:
                        return text
                    last = f"empty answer: {json.dumps(data)[:300]}"
                    continue
                last = f"{r.status_code}: {r.text[:500]}"
                if r.status_code == 429 and "PerDay" in r.text:
                    raise LLMQuotaError(last)
                if r.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(self._backoff(attempt, r.text))
                    continue
                break  # 400/401/403/404: retrying won't help
        log.warning("llm call failed model=%s %s", model, last)
        if "API_KEY_INVALID" in last or last.startswith(("401", "403")):
            raise LLMError(last, "The server's GEMINI_API_KEY is invalid. Check it in Render.")
        raise LLMError(last)

    @staticmethod
    def _backoff(attempt: int, body: str | None) -> float:
        if body:
            m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', body)
            if m:
                return min(float(m.group(1)) + random.random(), 30.0)
        return float(min(2 ** (attempt + 1), 16) + random.random())

    async def json(self, system: str, user: str, schema: type[T], tier: Tier, temperature: float = 0.2) -> T:
        model = self.model_strong if tier == "strong" else self.model_fast
        contents: list[dict[str, Any]] = [{"role": "user", "parts": [{"text": user}]}]
        text = await self._generate(model, system, contents, temperature)
        try:
            return schema.model_validate_json(_extract_json(text))
        except ValidationError as e:
            # One repair attempt: show the model its answer and the validation errors.
            contents += [
                {"role": "model", "parts": [{"text": text}]},
                {
                    "role": "user",
                    "parts": [
                        {"text": f"That JSON did not match the required shape:\n{e}\nReturn only the corrected JSON."}
                    ],
                },
            ]
            text = await self._generate(model, system, contents, 0.0)
            try:
                return schema.model_validate_json(_extract_json(text))
            except ValidationError as e2:
                raise LLMError(f"invalid JSON from {model}: {e2}") from e2


class Embedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass
class GeminiEmbedder:
    """Text embeddings for the Round 3 comparison (free tier). One batch call per list of texts."""

    api_key: str
    model: str
    dimensions: int = 768
    timeout: float = 30.0
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    transport: httpx.AsyncBaseTransport | None = None

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        body = {
            "requests": [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": t}]},
                    "taskType": "SEMANTIC_SIMILARITY",
                    "outputDimensionality": self.dimensions,
                }
                for t in texts
            ]
        }
        url = f"{self.base_url}/models/{self.model}:batchEmbedContents"
        last = ""
        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(3):
                try:
                    r = await client.post(url, json=body, headers={"x-goog-api-key": self.api_key})
                except httpx.HTTPError as e:
                    last = f"network: {e!r}"
                    await asyncio.sleep(GeminiLLM._backoff(attempt, None))
                    continue
                if r.status_code == 200:
                    return [list(map(float, e["values"])) for e in r.json()["embeddings"]]
                last = f"{r.status_code}: {r.text[:300]}"
                if r.status_code in (429, 500, 502, 503, 504) and "PerDay" not in r.text:
                    await asyncio.sleep(GeminiLLM._backoff(attempt, r.text))
                    continue
                break
        log.warning("embedding failed model=%s %s", self.model, last)
        raise LLMError(last)


def make_embedder(settings: Settings) -> Embedder | None:
    if settings.llm_provider == "gemini" and settings.gemini_api_key:
        return GeminiEmbedder(
            api_key=settings.gemini_api_key, model=settings.llm_model_embed, dimensions=settings.embed_dimensions
        )
    return None


def make_llm(settings: Settings) -> LLM | None:
    """The configured LLM, or None when no key is set (the app then runs without AI)."""
    if settings.llm_provider == "gemini" and settings.gemini_api_key:
        return GeminiLLM(
            api_key=settings.gemini_api_key,
            model_fast=settings.llm_model_fast,
            model_strong=settings.llm_model_strong,
            timeout=settings.llm_timeout_seconds,
            max_concurrency=settings.llm_max_concurrency,
        )
    return None
