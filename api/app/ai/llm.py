"""Provider-neutral LLM wrapper (CLAUDE.md 2, 16).

Everything in the app calls ``LLM.json(...)``: a system prompt, a user prompt, a Pydantic model for
the answer, and a tier ("fast" for conversation, "strong" for twists and judging). The answer is
always JSON validated by Pydantic; one repair attempt is made if the model returns bad JSON.

Two providers, both over plain REST with httpx (no SDK dependency):

- ``ollama`` (default since 15 Dec 2026): Ollama Cloud's ``/api/chat`` with an API key, or a self-hosted
  Ollama server (set ``OLLAMA_BASE_URL``, no key needed).
- ``gemini``: Google Gemini's REST API.

Both use few calls per turn, a small concurrency cap and retries with backoff. A used-up quota or
credit balance is not retried, since it won't recover in seconds.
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
    def __init__(
        self,
        message: str,
        user_message: str = "Today's free AI quota is used up. It resets at midnight US Pacific time (1:30 PM in India).",
    ) -> None:
        super().__init__(message, user_message)


def prompt(name: str) -> str:
    """Prompts are versioned files in app/ai/prompts (e.g. ``judge_code.v1``)."""
    return (PROMPTS / f"{name}.md").read_text()


def strict_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """The JSON schema sent to the model, with every field required. Our models have defaults so a
    sloppy answer still parses, but a small model told that a field is optional simply leaves it out."""

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(n) for n in node]
        if not isinstance(node, dict):
            return node
        out = {k: walk(v) for k, v in node.items()}
        if isinstance(node.get("properties"), dict):
            out["required"] = list(node["properties"])
        return out

    result: dict[str, Any] = walk(schema.model_json_schema())
    return result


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


def _ollama_error_text(r: httpx.Response) -> str:
    """Ollama's error message (JSON ``{"error": "..."}``), or the start of the raw body."""
    try:
        err = r.json().get("error")
        if isinstance(err, str) and err.strip():
            return err.strip()[:300]
    except ValueError:
        pass
    return r.text.strip()[:300]


@dataclass
class OllamaLLM:
    """Ollama's native chat API: Ollama Cloud (https://ollama.com, Bearer API key) or a self-hosted server."""

    api_key: str
    model_fast: str
    model_strong: str
    base_url: str = "https://ollama.com"
    timeout: float = 60.0
    max_concurrency: int = 3
    max_attempts: int = 4
    # Local-model knobs (all off by default, which is right for Ollama Cloud):
    num_ctx: int = 0  # context window in tokens; local Ollama defaults to a small one that cuts long prompts
    think: str = ""  # "" = model default; "false"/"true", or "low"/"medium"/"high" for gpt-oss
    json_schema: bool = False  # send the Pydantic schema as `format` so the model must return that shape
    transport: httpx.AsyncBaseTransport | None = None
    usage: Usage = field(default_factory=Usage)

    def __post_init__(self) -> None:
        self._sem = asyncio.Semaphore(self.max_concurrency)

    def _think(self, model: str, tier: Tier) -> bool | str | None:
        if self.think:
            t = self.think.strip().lower()
            return {"true": True, "false": False}.get(t, t)
        if model.startswith("gpt-oss"):
            # gpt-oss always reasons; keep it short for chat and a little deeper for judging.
            return "medium" if tier == "strong" else "low"
        return None

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    async def _chat(
        self, model: str, messages: list[dict[str, str]], temperature: float, tier: Tier, fmt: str | dict[str, Any]
    ) -> str:
        options: dict[str, Any] = {"temperature": temperature}
        if self.num_ctx > 0:
            options["num_ctx"] = self.num_ctx
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": fmt,
            "options": options,
        }
        think = self._think(model, tier)
        if think is not None:
            body["think"] = think
        url = f"{self.base_url.rstrip('/')}/api/chat"
        last = ""
        async with self._sem, httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(self.max_attempts):
                t0 = time.monotonic()
                try:
                    r = await client.post(url, json=body, headers=self._headers())
                except httpx.ReadTimeout as e:
                    # The model is just slow; sending the same request again would redo the same work.
                    log.warning("llm call timed out model=%s after %ss", model, self.timeout)
                    raise LLMError(
                        f"timeout after {self.timeout}s",
                        f"The AI took longer than {self.timeout:.0f} seconds. "
                        "On a local model, raise LLM_TIMEOUT_SECONDS.",
                    ) from e
                except httpx.HTTPError as e:
                    last = f"network: {e!r}"
                    await asyncio.sleep(self._backoff(attempt))
                    continue
                if r.status_code == 200:
                    data = r.json()
                    self.usage.calls += 1
                    self.usage.tokens_in += int(data.get("prompt_eval_count") or 0)
                    self.usage.tokens_out += int(data.get("eval_count") or 0)
                    log.info(
                        "llm call model=%s ms=%d in=%s out=%s",
                        model,
                        (time.monotonic() - t0) * 1000,
                        data.get("prompt_eval_count"),
                        data.get("eval_count"),
                    )
                    text = str((data.get("message") or {}).get("content") or "")
                    if text.strip():
                        return text
                    last = f"empty answer: {json.dumps(data)[:300]}"
                    continue
                last = f"{r.status_code}: {r.text[:500]}"
                low = r.text.lower()
                if r.status_code == 402 or (r.status_code == 429 and ("usage limit" in low or "credits" in low)):
                    # Show Ollama's own wording so the owner can see which limit fired.
                    detail = _ollama_error_text(r) or "no message"
                    log.warning("ollama allowance error status=%s body=%s", r.status_code, r.text[:500])
                    raise LLMQuotaError(
                        last,
                        f"The AI service stopped this request: {detail}",
                    )
                if r.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(self._backoff(attempt))
                    continue
                break  # 400/401/403/404: retrying won't help
        log.warning("llm call failed model=%s %s", model, last)
        if last.startswith(("401", "403")):
            raise LLMError(last, "The server's OLLAMA_API_KEY is invalid. Check it in Render.")
        if last.startswith("404"):
            raise LLMError(last, f"The AI model {model} isn't available on this server. Check LLM_MODEL_FAST/STRONG.")
        raise LLMError(last)

    @staticmethod
    def _backoff(attempt: int) -> float:
        return float(min(2 ** (attempt + 1), 16) + random.random())

    async def json(self, system: str, user: str, schema: type[T], tier: Tier, temperature: float = 0.2) -> T:
        model = self.model_strong if tier == "strong" else self.model_fast
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        fmt: str | dict[str, Any] = strict_schema(schema) if self.json_schema else "json"
        text = await self._chat(model, messages, temperature, tier, fmt)
        try:
            return schema.model_validate_json(_extract_json(text))
        except ValidationError as e:
            messages += [
                {"role": "assistant", "content": text},
                {
                    "role": "user",
                    "content": f"That JSON did not match the required shape:\n{e}\nReturn only the corrected JSON.",
                },
            ]
            text = await self._chat(model, messages, 0.0, tier, fmt)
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


@dataclass
class OllamaEmbedder:
    """Embeddings from Ollama's /api/embed. Needs a server that hosts an embedding model (Ollama Cloud
    lists none as of Dec 2026, so this is for a self-hosted server, e.g. embeddinggemma at 768 dims)."""

    api_key: str
    model: str
    base_url: str
    dimensions: int = 768
    timeout: float = 30.0
    transport: httpx.AsyncBaseTransport | None = None

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        body = {"model": self.model, "input": texts, "dimensions": self.dimensions}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        url = f"{self.base_url.rstrip('/')}/api/embed"
        last = ""
        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(3):
                try:
                    r = await client.post(url, json=body, headers=headers)
                except httpx.HTTPError as e:
                    last = f"network: {e!r}"
                    await asyncio.sleep(OllamaLLM._backoff(attempt))
                    continue
                if r.status_code == 200:
                    return [list(map(float, e)) for e in r.json()["embeddings"]]
                last = f"{r.status_code}: {r.text[:300]}"
                if r.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(OllamaLLM._backoff(attempt))
                    continue
                break
        log.warning("embedding failed model=%s %s", self.model, last)
        raise LLMError(last)


DEFAULT_MODELS = {
    "ollama": ("gpt-oss:20b", "gpt-oss:120b"),
    "gemini": ("gemini-3.5-flash-lite", "gemini-3.8-flash"),
}


def make_embedder(settings: Settings) -> Embedder | None:
    """Embeddings for the Round 3 comparison, or None (records are then stored without a vector and
    the comparison falls back to the rubric score, which is what happens below 50 interviews anyway).

    An Ollama embedding model is used when ``OLLAMA_EMBED_MODEL`` is set; otherwise Gemini's free
    embeddings are used if ``GEMINI_API_KEY`` is still set (a separate quota from Gemini chat)."""
    if settings.ollama_embed_model:
        return OllamaEmbedder(
            api_key=settings.ollama_api_key,
            model=settings.ollama_embed_model,
            base_url=settings.ollama_base_url,
            dimensions=settings.embed_dimensions,
        )
    if settings.gemini_api_key:
        return GeminiEmbedder(
            api_key=settings.gemini_api_key, model=settings.llm_model_embed, dimensions=settings.embed_dimensions
        )
    return None


def make_llm(settings: Settings) -> LLM | None:
    """The configured LLM, or None when it has no key (the app then runs without AI)."""
    fast_default, strong_default = DEFAULT_MODELS.get(settings.llm_provider, ("", ""))
    fast = settings.llm_model_fast or fast_default
    strong = settings.llm_model_strong or strong_default
    if settings.llm_provider == "ollama":
        hosted = settings.ollama_base_url.rstrip("/") == "https://ollama.com"
        if hosted and not settings.ollama_api_key:
            return None
        return OllamaLLM(
            api_key=settings.ollama_api_key,
            model_fast=fast,
            model_strong=strong,
            base_url=settings.ollama_base_url,
            timeout=settings.llm_timeout_seconds,
            max_concurrency=settings.llm_max_concurrency,
            num_ctx=settings.ollama_num_ctx,
            think=settings.ollama_think,
            json_schema=settings.ollama_json_schema,
        )
    if settings.llm_provider == "gemini" and settings.gemini_api_key:
        return GeminiLLM(
            api_key=settings.gemini_api_key,
            model_fast=fast,
            model_strong=strong,
            timeout=settings.llm_timeout_seconds,
            max_concurrency=settings.llm_max_concurrency,
        )
    return None
