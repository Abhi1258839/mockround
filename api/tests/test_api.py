from __future__ import annotations

import uuid
from typing import Any

import asyncpg
import httpx
import pytest

from tests.conftest import FakeStorage, make_token

PDF = b"%PDF-1.4\n% test resume\n"
ALL_ROUNDS = ["coding", "fundamentals", "resume"]


@pytest.fixture
def client(app_client: tuple[httpx.AsyncClient, FakeStorage]) -> httpx.AsyncClient:
    return app_client[0]


async def upload_resume(client: httpx.AsyncClient, h: dict[str, str]) -> None:
    r = await client.post("/resumes", headers=h, files={"file": ("Priya_Resume.pdf", PDF, "application/pdf")})
    assert r.status_code == 201, r.text


async def start(client: httpx.AsyncClient, h: dict[str, str], rounds: list[str] | None = None) -> dict[str, Any]:
    r = await client.post(
        "/sessions", headers=h, json={"role": "sde-intern", "rounds": rounds or ["coding"], "language": "python"}
    )
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


async def test_health_is_public(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    assert r.json() == {"status": "ok"}


@pytest.mark.parametrize("auth", [None, "Bearer nonsense", "Basic abc"])
async def test_endpoints_need_a_valid_token(client: httpx.AsyncClient, auth: str | None) -> None:
    headers = {"Authorization": auth} if auth else {}
    assert (await client.get("/home", headers=headers)).status_code == 401


async def test_expired_or_wrongly_signed_tokens_are_rejected(client: httpx.AsyncClient) -> None:
    uid = uuid.uuid4()
    for token in (make_token(uid, exp_in=-10), make_token(uid, secret="x" * 40)):
        r = await client.get("/home", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


async def test_full_interview_flow(client: httpx.AsyncClient, new_user: Any) -> None:
    uid, h = await new_user()
    await upload_resume(client, h)
    s = await start(client, h, ALL_ROUNDS)
    sid = s["id"]
    assert s["currentRound"] == "coding" and s["cutoff"] == 60
    p0, p1 = s["coding"]["problems"]
    assert p0["problem"]["difficulty"] in ("easy", "medium") and p1["problem"]["difficulty"] == "medium"
    # Server-only fields never reach the browser.
    raw = str(s)
    assert "reference_solution" not in raw and "referenceSolution" not in raw and "trickyInputs" not in raw
    assert p0["hints"] == []

    # Hints: three, then refused.
    for n in (1, 2, 3):
        r = await client.post(f"/sessions/{sid}/hint", headers=h, json={"problemIndex": 0})
        assert r.status_code == 200 and r.json()["hintsUsed"] == n
    assert (await client.post(f"/sessions/{sid}/hint", headers=h, json={"problemIndex": 0})).status_code == 409
    # Can't move on before submitting.
    assert (await client.post(f"/sessions/{sid}/next", headers=h, json={})).status_code == 409

    code = "def f(a):\n    seen = {}\n    for x in a:\n        seen[x] = 1\n    return seen\n"
    r = await client.post(
        f"/sessions/{sid}/submit",
        headers=h,
        json={"problemIndex": 0, "language": "python", "code": code, "approachGiven": True},
    )
    assert r.status_code == 200
    review = r.json()
    assert review["placeholder"] and review["fullyCorrect"] and len(review["followups"]) == 4
    # Submitting twice is refused.
    again = await client.post(
        f"/sessions/{sid}/submit", headers=h, json={"problemIndex": 0, "language": "python", "code": code}
    )
    assert again.status_code == 409

    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={"followupsAnswered": 4})).json()
    assert s["coding"]["current"] == 1 and s["coding"]["stage"] == "solve"
    p0 = s["coding"]["problems"][0]
    # 25 + 15 + 6 + 7 = 53 code; explanation 5 + 20 = 25; hints -15 -> 63
    assert p0["score"] == 63 and len(p0["hints"]) == 3

    await client.post(
        f"/sessions/{sid}/submit", headers=h, json={"problemIndex": 1, "language": "python", "code": "pass"}
    )
    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={"followupsAnswered": 0})).json()
    result = s["coding"]["result"]
    assert s["coding"]["stage"] == "result"
    assert result["scores"] == [63, 0] and result["average"] == 31.5 and not result["cleared"]

    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={})).json()
    assert s["currentRound"] == "fundamentals" and s["practiceMode"] is True
    topics = s["fundamentals"]["topics"]
    assert [t["subject"] for t in topics] == ["DSA", "OOP", "DBMS", "OS", "CN"]
    assert "keyPoints" not in str(s) and "key_points" not in str(s)

    # Round 2 is driven by the server. Without an AI key, answers of 12+ words count as good (7/10).
    async def talk(action: str, text: str = "") -> dict[str, Any]:
        r = await client.post(f"/sessions/{sid}/talk", headers=h, json={"action": action, "text": text})
        assert r.status_code == 200, r.text
        out: dict[str, Any] = r.json()
        return out

    long = "this is a fairly long answer with many words in it to count as good"
    s = await talk("start")
    assert len(s["fundamentals"]["chat"]) == 1 and s["fundamentals"]["level"] == 1
    assert len((await talk("start"))["fundamentals"]["chat"]) == 1  # idempotent
    for level in (2, 3, 4):
        s = await talk("answer", long)
        assert s["fundamentals"]["level"] == level
    s = await talk("answer", long)  # level 4 answered well: next subject
    f = s["fundamentals"]
    assert f["current"] == 1 and f["topics"][0]["status"] == "done" and f["topics"][0]["depthReached"] == 4
    assert f["level"] == 2  # a full first topic earns skipping the definition question
    await talk("answer", "no idea")
    s = await talk("answer", "still no idea")  # missed it: the skipped level 1 is asked after all
    assert s["fundamentals"]["current"] == 1 and s["fundamentals"]["level"] == 1
    s = await talk("answer", "no idea")  # weak: one nudge
    assert s["fundamentals"]["current"] == 1 and s["fundamentals"]["chat"][-1]["speaker"] == "ai"
    s = await talk("answer", "still no idea")  # weak again: move on
    assert s["fundamentals"]["current"] == 2
    s = await talk("skip")
    assert s["fundamentals"]["current"] == 3 and s["fundamentals"]["topics"][2]["skipped"]

    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={})).json()
    # DSA 70 (all four levels at 7/10), OOP 10.7 (3/10 at levels 1 and 2), DBMS skipped 0. Weights 30, 20, 20.
    assert s["currentRound"] == "resume" and s["fundamentals"]["score"] == round((70 * 30 + 10.7 * 20) / 70)
    assert s["resume"]["isSample"] is True and len(s["resume"]["claims"]) == 3

    # Round 3: the 7-step ladder on the first claim, then the timer ends the round.
    fourteen = "I built the backend API myself and chose it for speed and low cost"
    s = await talk("start")
    for step in range(1, 7):
        s = await talk("answer", fourteen)
        assert s["resume"]["step"] == step
    s = await talk("answer", fourteen)
    assert s["resume"]["current"] == 1 and s["resume"]["step"] == 0
    assert (await client.post(f"/sessions/{sid}/talk", headers=h, json={"action": "skip"})).status_code == 400
    s = await talk("end")
    assert s["resume"]["finished"]

    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={})).json()
    assert s["status"] == "completed" and s["currentRound"] is None
    assert (await client.post(f"/sessions/{sid}/next", headers=h, json={})).status_code == 409

    card = (await client.get(f"/sessions/{sid}/scorecard", headers=h)).json()
    assert card["status"] == "ready"
    assert card["perRound"]["coding"]["score"] == 32 and card["perRound"]["coding"]["passed"] is False
    resume = card["perRound"]["resume"]
    # Rubric 88 (4 x (8 + 14/2 + 7)); no college entered = private, fixed factor 50 -> 7.5 of 15.
    assert resume["absolute"] == 88 and resume["relative"] is None and resume["collegePoints"] == 7.5
    assert resume["score"] == round(7.5 + 0.85 * 88)
    fund = card["perRound"]["fundamentals"]["score"]
    assert card["overall"] == round(32 * 0.5 + fund * 0.3 + resume["score"] * 0.2)
    assert any("DBMS" in f["text"] and f["href"].startswith("/practice?") for f in card["fixes"])

    home = (await client.get("/home", headers=h)).json()
    assert home["user"] == {"name": "Priya", "initial": "P"}
    assert home["readiness"]["overall"] == card["overall"]
    assert home["recent"][0]["passed"] is False
    assert home["weakSpots"][0]["label"].startswith("DBMS: ")
    assert home["batch"]["interviewsThisWeek"] >= 1

    progress = (await client.get("/progress", headers=h)).json()
    assert progress["overallByInterview"] == [card["overall"]]
    assert progress["batchRank"].startswith("Top ")
    patterns = (await client.get("/practice/patterns", headers=h)).json()
    assert sum(p["done"] for p in patterns) == 2 and sum(p["total"] for p in patterns) == 5
    subjects = {t["label"]: t["percent"] for t in (await client.get("/practice/topics", headers=h)).json()}
    assert subjects["DSA"] == 70 and subjects["DBMS"] == 0


async def test_other_users_cannot_see_a_session(client: httpx.AsyncClient, new_user: Any) -> None:
    _, a = await new_user()
    _, b = await new_user()
    s = await start(client, a)
    assert (await client.get(f"/sessions/{s['id']}", headers=b)).status_code == 404
    assert (await client.post(f"/sessions/{s['id']}/hint", headers=b, json={"problemIndex": 0})).status_code == 404
    assert (await client.get(f"/sessions/{s['id']}/scorecard", headers=b)).status_code == 404


async def test_resume_round_needs_a_resume_and_a_pdf(client: httpx.AsyncClient, new_user: Any) -> None:
    _, h = await new_user()
    r = await client.post("/sessions", headers=h, json={"role": "sde-intern", "rounds": ["resume"]})
    assert r.status_code == 400
    bad = await client.post("/resumes", headers=h, files={"file": ("cv.pdf", b"hello", "application/pdf")})
    assert bad.status_code == 400
    assert (await client.get("/resumes/latest", headers=h)).json() is None
    await upload_resume(client, h)
    latest = (await client.get("/resumes/latest", headers=h)).json()
    assert latest["fileName"] == "Priya_Resume.pdf" and latest["parsed"] is False


async def test_end_interview_early_scores_what_was_done(client: httpx.AsyncClient, new_user: Any) -> None:
    _, h = await new_user()
    s = await start(client, h, ["coding", "fundamentals"])
    s = (await client.post(f"/sessions/{s['id']}/next", headers=h, json={"endInterview": True})).json()
    assert s["status"] == "completed" and s["coding"]["result"]["scores"] == [0, 0]
    card = (await client.get(f"/sessions/{s['id']}/scorecard", headers=h)).json()
    assert list(card["perRound"]) == ["coding"]


async def test_new_interview_avoids_seen_variants(client: httpx.AsyncClient, new_user: Any) -> None:
    _, h = await new_user()
    first = await start(client, h)
    second = await start(client, h)
    ids1 = {p["problem"]["id"] for p in first["coding"]["problems"]}
    ids2 = {p["problem"]["id"] for p in second["coding"]["problems"]}
    # 5 variants in the seed: 2 easy, 3 medium. The second interview can find 2 unseen ones.
    assert not ids1 & ids2


async def test_daily_limit(client: httpx.AsyncClient, new_user: Any) -> None:
    _, h = await new_user()
    for _ in range(3):
        await start(client, h)
    r = await client.post("/sessions", headers=h, json={"role": "sde-intern", "rounds": ["coding"]})
    assert r.status_code == 429


async def test_experiences_are_moderated(client: httpx.AsyncClient, new_user: Any, database_url: str) -> None:
    _, a = await new_user()
    _, b = await new_user()
    body = {
        "company": "Acme",
        "role": "SDE intern",
        "month": "2026-08",
        "rounds": "OA -> 2 technical",
        "topics": ["heaps", " "],
    }
    r = await client.post("/experiences", headers=a, json=body)
    assert r.status_code == 201 and r.json()["approved"] is False and r.json()["topics"] == ["heaps"]
    assert [e["company"] for e in (await client.get("/experiences", headers=a)).json()] == ["Acme"]
    assert (await client.get("/experiences", headers=b)).json() == []
    conn = await asyncpg.connect(database_url)
    await conn.execute("update public.experiences set approved = true")
    await conn.close()
    assert len((await client.get("/experiences", headers=b)).json()) == 1


async def test_roles_and_unknown_role(client: httpx.AsyncClient, new_user: Any) -> None:
    roles = (await client.get("/roles")).json()
    assert roles[0] == {"id": "sde-intern", "label": "SDE intern"}
    _, h = await new_user()
    r = await client.post("/sessions", headers=h, json={"role": "astronaut", "rounds": ["coding"]})
    assert r.status_code == 400
