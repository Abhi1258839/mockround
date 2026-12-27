"""Voice interviews: the same prompts, plus what a model needs to know about speech recognition."""

from __future__ import annotations

from app.ai.llm import LLM, T, Tier, prompt


class SpokenLLM:
    """Adds the voice note to every prompt, so each judge and interviewer call reads misheard words fairly."""

    def __init__(self, inner: LLM) -> None:
        self.inner = inner

    async def json(self, system: str, user: str, schema: type[T], tier: Tier, temperature: float = 0.2) -> T:
        return await self.inner.json(f"{system}\n\n{prompt('spoken_answer.v1')}", user, schema, tier, temperature)


def for_mode(llm: LLM | None, mode: str) -> LLM | None:
    return SpokenLLM(llm) if llm is not None and mode == "voice" else llm
