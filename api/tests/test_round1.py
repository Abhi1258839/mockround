"""Round 1 live: twists, judge, interviewer, grading. The LLM is always mocked."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.ai.interviewer import ApproachOut, AssessOut, ChatOut
from app.ai.judge import JudgeOut, judge_code, to_review
from app.ai.llm import GeminiLLM, LLMError, LLMQuotaError, OllamaEmbedder, OllamaLLM, Tier, make_llm
from app.ai.twist import CheckOut, TwistOut, make_twist, normalise

VARIANT: dict[str, Any] = {
    "id": "v1",
    "title": "Pair sum",
    "statement": "Return indices of two numbers adding to t.",
    "examples": [{"input": "a = [1, 4], t = 5", "output": "[0, 1]"}],
    "constraints": "2 <= n",
    "reference_solution": "def f(a, t): ...",
    "brute_force": "def f(a, t): ...",
    "optimal_time": "O(n)",
    "optimal_space": "O(n)",
    "tricky_inputs": [{"input": "a = [1, 1], t = 2", "expected_output": "[0, 1]", "why_tricky": "dupes"}],
    "followups": [{"question": "Why a hash map?", "key_points": ["O(1) lookup"]}],
    "hints": ["h1", "h2", "h3"],
    "starter_code": {"python": "def f(a, t):\n    pass\n"},
}

TWIST = {
    "twist_kind": "story",
    "twist_summary": "Shop story",
    "title": "Two gift prices",
    "statement": "A shop has prices a. Return indices of two prices adding to t.",
    "examples": [{"input": "a = [1, 4], t = 5", "output": "[0, 1]"}],
    "constraints": ["2 <= n"],
    "reference_solution": "def f(a, t): ...",
    "tests": [
        {"input": f"a = [{k}, 1], t = {k + 1}", "expected_output": "[0, 1]", "why_tricky": "x"} for k in range(5)
    ],
    "hints": ["t1", "t2", "t3"],
    "followups": [
        {"question": "Why a hash map?", "key_points": ["O(1) lookup"]},
        {"question": "Space?", "key_points": []},
    ],
    "optimal_time": "O(n)",
    "optimal_space": "O(n)",
}


def judge_out(score: float = 35, fully: bool = True, conf: str = "high", match: bool = True) -> dict[str, Any]:
    return {
        "approach_summary": "hash map",
        "direction": "same",
        "traces": [
            {
                "input": "a = [1, 4], t = 5",
                "expected": "[0, 1]",
                "predicted": "[0, 1]" if match else "[]",
                "match": match,
            }
        ],
        "correctness": {"score": score, "reason": "ok"},
        "efficiency": {"score": 20, "time": "O(n)", "space": "O(n)", "reason": "optimal"},
        "edge_cases": {"score": 10, "reason": "ok"},
        "code_quality": {"score": 9, "reason": "ok"},
        "bugs": [],
        "weak_spots_for_followups": ["duplicates"],
        "approach_explanation": {"score": 5, "reason": "clear idea"},
        "followup_questions": ["What if all values are equal?", "Why a hash map?", "Space?"],
        "fully_correct": fully,
        "confidence": conf,
    }


class FakeLLM:
    """Answers by schema. Each value is a dict or a callable(user_prompt) -> dict; lists are consumed in order."""

    def __init__(self, answers: dict[type[BaseModel], Any]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, Tier]] = []

    async def json(self, system: str, user: str, schema: type[Any], tier: Tier, temperature: float = 0.2) -> Any:
        self.calls.append((schema.__name__, tier))
        a = self.answers[schema]
        if isinstance(a, list):
            a = a.pop(0)
        if callable(a):
            a = a(user)
        if isinstance(a, Exception):
            raise a
        return schema.model_validate(a)


def checker_agreeing(user: str) -> dict[str, Any]:
    n = sum(1 for ln in user.splitlines() if ln[:1].isdigit() and ". " in ln)
    return {"results": [{"n": i + 1, "output": "[0,1]"} for i in range(n)], "confidence": "high"}


# ---------------------------------------------------------------- twists


async def test_twist_served_only_when_checker_agrees() -> None:
    llm = FakeLLM({TwistOut: TWIST, CheckOut: checker_agreeing})
    out = await make_twist(llm, VARIANT)
    assert out.passed and out.twist and out.twist.title == "Two gift prices"
    # The checker is never shown the writer's expected outputs.
    assert llm.calls == [("TwistOut", "strong"), ("CheckOut", "strong")]


async def test_twist_rejected_on_any_mismatch_or_low_confidence() -> None:
    def one_wrong(user: str) -> dict[str, Any]:
        r = checker_agreeing(user)
        r["results"][3]["output"] = "[-1, -1]"
        return r

    out = await make_twist(FakeLLM({TwistOut: TWIST, CheckOut: one_wrong}), VARIANT)
    assert not out.passed and len(out.mismatches) == 1

    def unsure(user: str) -> dict[str, Any]:
        return {**checker_agreeing(user), "confidence": "medium"}

    assert not (await make_twist(FakeLLM({TwistOut: TWIST, CheckOut: unsure}), VARIANT)).passed


def test_normalise() -> None:
    assert normalise("[0, 1]") == normalise("[0,1]")
    assert normalise('"ab"') == normalise("'ab'")
    assert normalise("True") == normalise("true")


# ---------------------------------------------------------------- judge


def test_review_clamps_and_rejects_fully_correct_with_failing_trace() -> None:
    r = to_review(JudgeOut.model_validate(judge_out(score=99, fully=True, match=False)), [])
    assert r.correctness.score == 35 and r.fully_correct is False


async def test_judge_runs_twice_and_flags_disagreement() -> None:
    llm = FakeLLM({JudgeOut: [judge_out(conf="low"), judge_out(score=10, fully=False, match=False)]})
    r = await judge_code(llm, {**VARIANT}, "code", "python", "")
    assert len(llm.calls) == 2
    assert r.confidence == "low" and r.fully_correct is False


async def test_judge_single_call_when_confident() -> None:
    llm = FakeLLM({JudgeOut: [judge_out()]})
    r = await judge_code(llm, {**VARIANT}, "code", "python", "")
    assert len(llm.calls) == 1 and r.fully_correct and r.followups[0] == "What if all values are equal?"


# ---------------------------------------------------------------- Gemini wrapper (HTTP mocked)


class Ok(BaseModel):
    ok: bool


def gemini(handler: Callable[[httpx.Request], httpx.Response]) -> GeminiLLM:
    llm = GeminiLLM(api_key="k", model_fast="fast-m", model_strong="strong-m", transport=httpx.MockTransport(handler))
    llm._backoff = lambda attempt, body: 0  # type: ignore[method-assign]
    return llm


def answer(text: str) -> httpx.Response:
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}], "usageMetadata": {}})


async def test_gemini_retries_rate_limit_then_parses_fenced_json() -> None:
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.path)
        assert req.headers["x-goog-api-key"] == "k"
        if len(seen) == 1:
            return httpx.Response(429, text='{"error": {"details": [{"retryDelay": "1s"}]}}')
        return answer('```json\n{"ok": true}\n```')

    out = await gemini(handler).json("sys", "hi", Ok, "strong")
    assert out.ok and seen == ["/v1beta/models/strong-m:generateContent"] * 2


async def test_gemini_daily_quota_fails_fast() -> None:
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, text='{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}')

    with pytest.raises(LLMQuotaError):
        await gemini(handler).json("sys", "hi", Ok, "fast")
    assert calls == 1


async def test_gemini_repairs_bad_json_once() -> None:
    answers = iter(['{"nope": 1}', '{"ok": false}'])
    out = await gemini(lambda req: answer(next(answers))).json("s", "u", Ok, "fast")
    assert out.ok is False
    with pytest.raises(LLMError):
        await gemini(lambda req: answer("not json")).json("s", "u", Ok, "fast")


# ---------------------------------------------------------------- Ollama wrapper (HTTP mocked)


def ollama(handler: Callable[[httpx.Request], httpx.Response]) -> OllamaLLM:
    llm = OllamaLLM(
        api_key="k", model_fast="gpt-oss:20b", model_strong="gpt-oss:120b", transport=httpx.MockTransport(handler)
    )
    llm._backoff = lambda attempt: 0  # type: ignore[method-assign]
    return llm


def ollama_answer(text: str) -> httpx.Response:
    return httpx.Response(
        200, json={"message": {"role": "assistant", "content": text}, "prompt_eval_count": 5, "eval_count": 2}
    )


async def test_ollama_retries_then_parses_and_sends_key_and_model() -> None:
    bodies: list[dict[str, object]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/api/chat" and req.headers["authorization"] == "Bearer k"
        bodies.append(json.loads(req.content))
        if len(bodies) == 1:
            return httpx.Response(503, text="busy")
        return ollama_answer('```json\n{"ok": true}\n```')

    llm = ollama(handler)
    out = await llm.json("sys", "hi", Ok, "strong")
    assert out.ok and len(bodies) == 2
    b = bodies[1]
    assert b["model"] == "gpt-oss:120b" and b["format"] == "json" and b["stream"] is False and b["think"] == "medium"
    assert b["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
    assert llm.usage.tokens_in == 5


async def test_ollama_usage_limit_fails_fast_and_repairs_json() -> None:
    calls = 0

    def limit(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, json={"error": "you have reached your weekly usage limit"})

    with pytest.raises(LLMQuotaError) as info:
        await ollama(limit).json("s", "u", Ok, "fast")
    assert calls == 1
    assert "weekly usage limit" in info.value.user_message
    answers = iter(['{"nope": 1}', '{"ok": false}'])
    assert (await ollama(lambda req: ollama_answer(next(answers))).json("s", "u", Ok, "fast")).ok is False


async def test_ollama_embedder_and_factory() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        assert req.url.path == "/api/embed" and body["dimensions"] == 768
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2]] * len(body["input"])})

    emb = OllamaEmbedder(
        api_key="", model="embeddinggemma", base_url="http://x", transport=httpx.MockTransport(handler)
    )
    assert await emb.embed(["a", "b"]) == [[0.1, 0.2], [0.1, 0.2]]

    from app.config import Settings

    assert make_llm(Settings(llm_provider="ollama", ollama_api_key="")) is None
    llm = make_llm(Settings(llm_provider="ollama", ollama_api_key="k"))
    assert isinstance(llm, OllamaLLM) and llm.model_fast == "gpt-oss:20b" and llm.model_strong == "gpt-oss:120b"
    local = make_llm(Settings(llm_provider="ollama", ollama_base_url="http://localhost:11434", llm_model_fast="m"))
    assert isinstance(local, OllamaLLM) and local.model_fast == "m"


async def test_ollama_local_options() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(req.content))
        return ollama_answer('{"ok": true}')

    from app.config import Settings

    llm = make_llm(
        Settings(
            llm_provider="ollama",
            ollama_base_url="http://localhost:11434",
            llm_model_fast="qwen3.5:9b",
            llm_model_strong="qwen3.5:9b",
            ollama_num_ctx=16384,
            ollama_think="false",
            ollama_json_schema=True,
        )
    )
    assert isinstance(llm, OllamaLLM)
    llm.transport = httpx.MockTransport(handler)
    assert (await llm.json("s", "u", Ok, "strong")).ok
    b = bodies[0]
    assert b["model"] == "qwen3.5:9b" and b["think"] is False and b["options"]["num_ctx"] == 16384
    assert b["format"]["properties"]["ok"]["type"] == "boolean"

    # A non-gpt-oss model with no OLLAMA_THINK gets no think field (the model's own default).
    plain = ollama(handler)
    plain.model_fast = "qwen3.5:9b"
    await plain.json("s", "u", Ok, "fast")
    assert "think" not in bodies[-1] and bodies[-1]["format"] == "json" and "num_ctx" not in bodies[-1]["options"]


async def test_ollama_timeout_is_not_retried() -> None:
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(LLMError) as info:
        await ollama(handler).json("s", "u", Ok, "strong")
    assert calls == 1 and "LLM_TIMEOUT_SECONDS" in info.value.user_message


# ---------------------------------------------------------------- full Round 1 through the API


async def test_round_one_live_end_to_end(app_client: Any, new_user: Any) -> None:
    client, _ = app_client
    app = client._transport.app
    llm = FakeLLM(
        {
            TwistOut: lambda u: TWIST,
            CheckOut: checker_agreeing,
            JudgeOut: lambda u: judge_out(),
            ApproachOut: lambda u: {"idea": "map", "example_result": "?", "verdict": "unclear"},
            ChatOut: lambda u: {"intent": "approach", "say": "What does that return on the first example?"},
            AssessOut: [
                {"score": 4, "verdict": "partial", "note": "vague", "say": "Which index wins?", "action": "probe"},
                {"score": 8, "verdict": "correct", "note": "good", "say": "Okay.", "action": "next"},
            ],
        }
    )
    app.state.llm = llm
    try:
        _, headers = await new_user()
        r = await client.post("/sessions", json={"role": "sde-intern", "rounds": ["coding"]}, headers=headers)
        assert r.status_code == 201, r.text
        sid = r.json()["id"]
        for _ in range(100):  # the twists are written in the background
            s = (await client.get(f"/sessions/{sid}", headers=headers)).json()
            if not any(p["preparing"] for p in s["coding"]["problems"]):
                break
            await asyncio.sleep(0.02)
        assert [p["problem"]["title"] for p in s["coding"]["problems"]] == ["Two gift prices"] * 2
        assert "reference" not in json.dumps(s).lower()

        r = await client.post(f"/sessions/{sid}/hint", json={"problemIndex": 0}, headers=headers)
        assert r.json()["hint"] == "t1"  # hints come from the twist, not the original

        r = await client.post(
            f"/sessions/{sid}/chat", json={"problemIndex": 0, "text": "Hash map of seen values."}, headers=headers
        )
        assert r.json()["reply"] == "What does that return on the first example?"

        code = "def f(a, t):\n    seen = {}\n    for i, x in enumerate(a):\n        if t - x in seen:\n            return [seen[t - x], i]\n        seen[x] = i\n"
        r = await client.post(
            f"/sessions/{sid}/submit", json={"problemIndex": 0, "language": "python", "code": code}, headers=headers
        )
        assert r.status_code == 200, r.text
        assert r.json()["fullyCorrect"] and not r.json()["placeholder"]

        # Each follow-up answer is judged before points are given: first a vague answer and a probe...
        r = await client.post(f"/sessions/{sid}/chat", json={"problemIndex": 0, "text": "It works."}, headers=headers)
        body = r.json()
        assert body["reply"] == "Which index wins?" and body["followupIndex"] == 0
        assert body["assessment"]["score"] == 4 and body["explanation"] == round(5 + 0.4 * 6)
        # ...then a better answer, which replaces the score for that question and moves on.
        r = await client.post(
            f"/sessions/{sid}/chat", json={"problemIndex": 0, "text": "The earlier one."}, headers=headers
        )
        body = r.json()
        assert body["reply"] == "Okay. Why a hash map?" and body["followupIndex"] == 1
        assert body["explanation"] == round(5 + 0.8 * 6)

        s = (await client.post(f"/sessions/{sid}/next", json={"followupsAnswered": 4}, headers=headers)).json()
        p0 = s["coding"]["problems"][0]
        # Unanswered questions earn nothing, whatever the browser reports.
        assert p0["explanation"] == 10 and p0["score"] == 35 + 20 + 10 + 9 + 10 - 5
        assert len(p0["assessments"]) == 1
        assert s["coding"]["current"] == 1

        names = [c[0] for c in llm.calls]
        assert names.count("JudgeOut") == 1 and names.count("AssessOut") == 2
        assert ("AssessOut", "strong") in llm.calls
    finally:
        app.state.llm = None
