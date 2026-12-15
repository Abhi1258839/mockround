"""Phase 5: Rounds 2 and 3. Pure rules, content checks, and the full flow with the LLM mocked."""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
import yaml

from app.ai import fundamentals as fai
from app.ai import resume_ai
from app.config import Settings
from app.content import load_content
from app.services import compare, resumes, round2, round3

ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------- pure rules


def test_topic_score_weights_depth() -> None:
    assert round2.topic_score([10, 10, 10, 10]) == 100
    assert round2.topic_score([None, None, None, None]) == 0
    assert round2.topic_score([7, 7, 7, 7]) == 70
    assert round2.topic_score([10, None, None, None]) == pytest.approx(14.3, abs=0.1)
    assert round2.topic_score([10, 3, None, None]) < round2.topic_score([10, 10, 3, None])


def test_depth_reached_stops_at_first_weak_level() -> None:
    assert round2.depth_reached([8, 6, 4, None]) == 2
    assert round2.depth_reached([5, 9, 9, 9]) == 0


def test_decide() -> None:
    assert round2.decide(8, nudged=False, topic_overtime=False) == "deeper"
    assert round2.decide(8, nudged=False, topic_overtime=True) == "move_on"
    assert round2.decide(3, nudged=False, topic_overtime=False) == "nudge"
    assert round2.decide(3, nudged=True, topic_overtime=False) == "move_on"


def test_pick_topics_one_per_subject_favours_weak_and_avoids_recent() -> None:
    content = load_content(ROOT / "content")
    plan = round2.pick_topics(content, "sde-intern", {}, set(), random.Random(1))
    assert [p["subject"] for p in plan] == ["DSA", "OOP", "DBMS", "OS", "CN"]
    weak = {("DBMS", "Indexing"): 0.0}
    recent = {("DBMS", t.topic) for t in content.topics["DBMS"] if t.topic != "Indexing"}
    hits = sum(
        round2.pick_topics(content, "sde-intern", weak, recent, random.Random(i))[2]["topic"] == "Indexing"
        for i in range(200)
    )
    assert hits > 120  # expected ~77%: weight 3 vs 9 x 0.1


def test_topic_files_are_complete() -> None:
    for name in ("dsa", "oop", "dbms", "os", "cn"):
        doc = yaml.safe_load((ROOT / "content/topics" / f"{name}.yaml").read_text())
        assert 10 <= len(doc["topics"]) <= 20, name
        for t in doc["topics"]:
            assert len(t["levels"]) == 4, t["topic"]
            for lv in t["levels"]:
                assert lv["question"] and lv["nudge"] and len(lv["key_points"]) >= 2


def test_percentile_and_combine() -> None:
    assert compare.percentile(50, [10, 20, 60, 70]) == 50
    assert compare.percentile(50, [50, 50]) == 50
    assert compare.percentile(50, []) is None
    assert compare.combine(80, None) == 80
    assert compare.combine(80, 40) == 60
    assert compare.norm_college("  IIT   Test ") == "iit test"


def test_college_matching_handles_abbreviations() -> None:
    content = load_content(ROOT / "content")
    cases = {
        "IIT Bombay": "Indian Institute of Technology Bombay",
        "B.Tech CSE, NIT Trichy": "National Institute of Technology Tiruchirappalli",
        "IIIT Hyderabad": "International Institute of Information Technology Hyderabad",
        "BITS Pilani": "Birla Institute of Technology and Science, Pilani",
        "MNNIT Allahabad": "Motilal Nehru National Institute of Technology Allahabad",
    }
    for text, name in cases.items():
        m = content.match_college(text)
        assert m is not None and m.name == name, text
    assert content.match_college("NIT") is None
    assert content.match_college("RV College of Engineering") is None


def test_college_factor_and_lookup() -> None:
    content = load_content(ROOT / "content")
    iitm = content.college("indian institute of technology  madras")
    assert iitm is not None and iitm.tier == "iit" and iitm.nirf_rank == 1
    other = content.college("Some Local College")
    assert other is not None and other.tier == "private" and other.nirf_rank is None
    assert compare.fixed_college_factor(iitm) == 100
    assert compare.fixed_college_factor(other) == 50
    nit = content.college("National Institute of Technology Warangal")
    assert (
        compare.relative_college_factor(nit, [compare.college_key("iit", 5), compare.college_key("private", None)])
        == 50
    )
    assert compare.combine(80, None, 100, 0.15) == round(15 + 0.85 * 80, 1)
    assert compare.combine(80, None, None, 0.15) == 80


def test_scrub_removes_contact_details() -> None:
    assert "@" not in resume_ai.scrub("mail me at a.b@x.com or +91 98765 43210, see https://x.dev/p")


def test_pick_claims_prefers_detailed_projects_then_experience() -> None:
    doc = {
        "projects": [
            {"id": "a", "name": "A", "stack": ["x"]},
            {"id": "b", "name": "B", "stack": ["x", "y", "z"], "claims": ["10k users"]},
        ],
        "experience": [{"org": "Org", "title": "Intern", "period": "2025"}],
    }
    claims = round3.pick_claims(doc)
    assert [c["id"] for c in claims] == ["b", "a", "exp-2"]


# ---------------------------------------------------------------- full flow, LLM mocked


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def json(self, system: str, user: str, schema: type[Any], tier: str, temperature: float = 0.2) -> Any:
        self.calls.append(schema.__name__)
        if schema is fai.QuestionsOut:
            return schema(levels=[{"question": f"Fresh question level {i + 1}?", "nudge": "Think."} for i in range(4)])
        if schema is fai.AnswerJudgement:
            return schema(score=9, covered=["x"], missing=[], note="Good.")
        if schema is resume_ai.ResumeParseOut:
            return schema(
                projects=[
                    {
                        "name": "Study Copilot",
                        "summary": "RAG app",
                        "stack": ["Python", "pgvector"],
                        "type": "web app",
                        "ownership": "Built the retrieval API; contact me at priya@example.com",
                        "claims": ["300 users"],
                    }
                ],
                skills=["Python"],
                college="B.Tech CSE, NIT Trichy",
            )
        if schema is resume_ai.LadderOut:
            return schema(action="next", say="Okay. Fake next question?")
        if schema is resume_ai.ClaimJudgement:
            return schema(
                ownership=20, depth=20, clarity=20, honesty=20, reason="Specific.", strength="Clear", fix="Depth"
            )
        raise AssertionError(schema)


class FakeEmbedder:
    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0] + [0.0] * 767 for _ in texts]


async def run_user(client: httpx.AsyncClient, h: dict[str, str], college: str) -> dict[str, Any]:
    r = await client.post("/resumes", headers=h, files={"file": ("cv.pdf", b"%PDF-1.4\n", "application/pdf")})
    assert r.status_code == 201, r.text
    for _ in range(100):
        info = (await client.get("/resumes/latest", headers=h)).json()
        if info["parseStatus"] != "pending":
            break
        await asyncio.sleep(0.02)
    assert info["parseStatus"] == "done", info
    project = info["content"]["projects"][0]
    assert "@" not in project["ownership"] and project["type"] == "web app"
    assert info["content"]["college"] == "National Institute of Technology Tiruchirappalli"
    # The correction screen: rename the project.
    project["name"] = "Study Copilot v2"
    r = await client.put(f"/resumes/{info['id']}", headers=h, json=info["content"])
    assert r.status_code == 200 and r.json()["confirmed"]
    prefilled = (await client.get("/profile", headers=h)).json()
    assert prefilled["college"] == "National Institute of Technology Tiruchirappalli" and prefilled["collegeListed"]
    profile = (await client.put("/profile", headers=h, json={"college": college})).json()
    assert profile["college"] == " ".join(college.split())

    s = (
        await client.post("/sessions", headers=h, json={"role": "sde-intern", "rounds": ["fundamentals", "resume"]})
    ).json()
    sid = s["id"]

    async def talk(action: str, text: str = "") -> dict[str, Any]:
        r = await client.post(f"/sessions/{sid}/talk", headers=h, json={"action": action, "text": text})
        assert r.status_code == 200, r.text
        out: dict[str, Any] = r.json()
        return out

    s = await talk("start")
    assert "Fresh question level 1?" in s["fundamentals"]["chat"][0]["text"]
    for _ in range(4):
        s = await talk("answer", "a good answer")
    assert s["fundamentals"]["topics"][0]["depthReached"] == 4 and s["fundamentals"]["current"] == 1
    s = await talk("end")
    assert s["fundamentals"]["finished"]
    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={})).json()
    assert s["fundamentals"]["score"] == 90  # only the DSA topic was answered: 9/10 at every level

    assert s["resume"]["isSample"] is False and s["resume"]["claims"][0]["name"] == "Study Copilot v2"
    await talk("start")
    s = await talk("answer", "I wrote the retrieval API and the caching layer")
    assert s["resume"]["step"] == 1 and s["resume"]["chat"][-1]["text"] == "Okay. Fake next question?"
    await talk("end")
    s = (await client.post(f"/sessions/{sid}/next", headers=h, json={})).json()
    assert s["status"] == "completed"
    card: dict[str, Any] = (await client.get(f"/sessions/{sid}/scorecard", headers=h)).json()
    return card


async def test_rounds_2_and_3_with_ai_and_comparison(
    app_client: tuple[httpx.AsyncClient, Any],
    new_user: Any,
    settings: Settings,
    database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = app_client[0]
    app = client._transport.app  # type: ignore[attr-defined]
    monkeypatch.setattr(app.state, "llm", FakeLLM(), raising=False)
    monkeypatch.setattr(app.state, "embedder", FakeEmbedder(), raising=False)
    monkeypatch.setattr(resumes, "pdf_text", lambda data: "resume text " * 50)
    monkeypatch.setattr(settings, "resume_compare_min_interviews", 1)
    monkeypatch.setattr(settings, "resume_college_min_peers", 1)

    ua, a = await new_user()
    first = await run_user(client, a, "  Test  College ")
    r = first["perRound"]["resume"]
    # No other interviews yet: rubric only for the answers (85%); unlisted college = private, fixed 50 -> 7.5/15.
    assert r["absolute"] == 80 and r["relative"] is None and "unlocks" in r["compareNote"]
    assert r["collegePoints"] == 7.5 and r["collegeMax"] == 15 and r["score"] == round(7.5 + 0.85 * 80)

    ub, b = await new_user()
    second = await run_user(client, b, "National Institute of Technology Warangal")
    r = second["perRound"]["resume"]
    # Same score as the one similar past claim: 50th percentile. NIT ranks above the one past (private)
    # college: college factor 100 -> 15/15. Score = 15 + 0.85 x (0.5 x 80 + 0.5 x 50).
    assert r["absolute"] == 80 and r["relative"] == 50 and r["collegePoints"] == 15
    assert r["score"] == round(15 + 0.85 * 65)
    assert r["groups"] == [{"label": "Similar projects overall", "percentile": 50, "peers": 1}]

    conn = await asyncpg.connect(database_url)
    rows = await conn.fetch(
        "select college, ownership, reason from public.resume_claim_records where user_id = any($1::uuid[])", [ua, ub]
    )
    await conn.close()
    assert rows and all("@" not in x["ownership"] for x in rows)
    assert {x["college"] for x in rows} == {"test college", "national institute of technology warangal"}
