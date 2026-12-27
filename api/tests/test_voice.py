"""Phase 6: what the server does differently for a voice interview."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
import pytest

from app.services import resumes
from tests.test_rounds_2_3 import FakeLLM

NOTE = "THIS IS A VOICE INTERVIEW"
TIMING = {"pauseMs": 2000, "replyMs": 1200, "voiceMs": 100, "totalMs": 3300}


class RecordingLLM(FakeLLM):
    def __init__(self) -> None:
        super().__init__()
        self.systems: list[str] = []

    async def json(self, system: str, user: str, schema: type[Any], tier: str, temperature: float = 0.2) -> Any:
        self.systems.append(system)
        return await super().json(system, user, schema, tier, temperature)


@pytest.mark.parametrize(("mode", "notes"), [("voice", 1), ("text", 0)])
async def test_models_are_told_once_that_answers_were_spoken(
    app_client: tuple[httpx.AsyncClient, Any], new_user: Any, monkeypatch: pytest.MonkeyPatch, mode: str, notes: int
) -> None:
    client = app_client[0]
    llm = RecordingLLM()
    monkeypatch.setattr(client._transport.app.state, "llm", llm, raising=False)  # type: ignore[attr-defined]
    monkeypatch.setattr(resumes, "pdf_text", lambda data: "resume text " * 50)
    _, h = await new_user()
    await client.post("/resumes", headers=h, files={"file": ("cv.pdf", b"%PDF-1.4\n", "application/pdf")})
    for _ in range(100):
        if (await client.get("/resumes/latest", headers=h)).json()["parseStatus"] != "pending":
            break
        await asyncio.sleep(0.02)
    llm.systems.clear()
    body = {"role": "sde-intern", "rounds": ["fundamentals", "resume"], "mode": mode}
    sid = (await client.post("/sessions", headers=h, json=body)).json()["id"]
    talk = f"/sessions/{sid}/talk"
    for _ in range(2):  # both rounds
        for step in ({"action": "start"}, {"action": "answer", "text": "a good answer"}, {"action": "end"}):
            r = await client.post(talk, headers=h, json=step)
            assert r.status_code == 200, r.text
        await client.post(f"/sessions/{sid}/next", headers=h, json={})
    assert {"QuestionsOut", "JudgeOut", "LadderOut", "ClaimJudgement"} <= set(llm.calls)
    assert [s.count(NOTE) for s in llm.systems] == [notes] * len(llm.systems)


async def test_voice_timing_is_logged_for_the_owner_only(
    app_client: tuple[httpx.AsyncClient, Any], new_user: Any, caplog: pytest.LogCaptureFixture
) -> None:
    client = app_client[0]
    _, h = await new_user()
    _, other = await new_user()
    body = {"role": "sde-intern", "rounds": ["fundamentals"], "mode": "voice"}
    sid = (await client.post("/sessions", headers=h, json=body)).json()["id"]
    with caplog.at_level(logging.INFO):
        r = await client.post(f"/sessions/{sid}/voice-timing", headers=h, json=TIMING)
    assert r.status_code == 200 and "pause_ms=2000 reply_ms=1200 voice_ms=100 total_ms=3300" in caplog.text
    assert (await client.post(f"/sessions/{sid}/voice-timing", headers=other, json=TIMING)).status_code == 404
    bad = {**TIMING, "totalMs": -1}
    assert (await client.post(f"/sessions/{sid}/voice-timing", headers=h, json=bad)).status_code == 422
