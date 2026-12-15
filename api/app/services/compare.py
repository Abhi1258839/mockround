"""Round 3 comparison ("RAG" over past judged claims). Server-only; other students never see records.

Each judged Round 3 claim is stored as an anonymised record: role, college (name, tier, NIRF rank),
project type, stack, claimed ownership, the judge's score and reason, and an embedding of the
anonymised project summary. For a new claim we retrieve the most similar past claims (pgvector cosine
distance) and take the student's percentile among them: overall for the role, within their college,
within their tier, and within each tier above theirs.

The college factor (decided by the owner, 15 Dec 2026) is a separate, configurable share of the
Round 3 score (default 15%): the student's college (tier, then NIRF rank) ranked against the colleges
of past students for the role, or a fixed tier/rank scale until enough data exists.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from app.config import Settings
from app.content import TIER_LABEL, TIERS, College
from app.db.pool import Conn

DIST = "operator(extensions.<=>)"
TIER_BASE = {"iit": 95.0, "nit": 82.0, "iiit": 78.0, "govt": 65.0, "private": 50.0}


def vector_literal(v: Sequence[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def percentile(mine: float, peers: Sequence[float]) -> float | None:
    """Share of peers scoring below (ties count half), 0-100."""
    if not peers:
        return None
    below = sum(1 for p in peers if p < mine)
    equal = sum(1 for p in peers if p == mine)
    return round((below + 0.5 * equal) / len(peers) * 100, 1)


def combine(
    absolute: float, relative: float | None, college_factor: float | None = None, college_weight: float = 0
) -> float:
    """Round 3 = college_weight x college factor + the rest split 50/50 between rubric and relative
    (rubric only while the comparison is hidden). Without a college factor the weight goes to the answers."""
    answers = absolute if relative is None else 0.5 * absolute + 0.5 * relative
    if college_factor is None or college_weight <= 0:
        return round(answers, 1)
    return round(college_weight * college_factor + (1 - college_weight) * answers, 1)


def norm_college(college: str | None) -> str | None:
    c = " ".join((college or "").lower().split())
    return c or None


def college_key(tier: str | None, rank: int | None) -> float:
    """Lower is stronger: tier first, then NIRF rank (unranked after ranked)."""
    t = TIERS.index(tier) if tier in TIERS else len(TIERS) - 1
    return t * 1000 + (rank if rank else 500)


def fixed_college_factor(c: College | None) -> float:
    """0-100 before enough data: tier base plus up to 5 points for a good NIRF rank."""
    if c is None:
        c = College(name="", tier="private", nirf_rank=None)
    bonus = max(0.0, (101 - c.nirf_rank) / 20) if c.nirf_rank else 0.0
    return round(min(100.0, TIER_BASE.get(c.tier, 50.0) + bonus), 1)


def relative_college_factor(c: College | None, peer_keys: Sequence[float]) -> float | None:
    """0-100: the share of past students (for this role) whose college ranks below the student's."""
    if not peer_keys:
        return None
    mine = college_key(c.tier if c else "private", c.nirf_rank if c else None)
    # Lower key is stronger, so flip signs to reuse percentile().
    return percentile(-mine, [-k for k in peer_keys])


async def store_record(
    conn: Conn,
    session_id: UUID,
    user_id: UUID,
    claim_index: int,
    role: str,
    college: College | None,
    claim: dict[str, Any],
    score: float,
    reason: str,
    embedding: Sequence[float] | None,
) -> None:
    await conn.execute(
        "insert into public.resume_claim_records (session_id, user_id, claim_index, role, college, college_tier, "
        "college_rank, project_type, stack, ownership, score, reason, embedding) "
        "values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13::extensions.vector) "
        "on conflict (session_id, claim_index) do nothing",
        session_id,
        user_id,
        claim_index,
        role,
        norm_college(college.name) if college else None,
        college.tier if college else "private",
        college.nirf_rank if college else None,
        claim.get("type") or "",
        list(claim.get("stack") or []),
        claim.get("ownership") or "",
        score,
        reason,
        vector_literal(embedding) if embedding else None,
    )


async def _peers(conn: Conn, where: str, args: list[Any], emb: str, k: int) -> list[float]:
    n = len(args)
    rows = await conn.fetch(
        f"select score from public.resume_claim_records where {where} and embedding is not null "
        f"order by embedding {DIST} ${n + 1}::extensions.vector limit ${n + 2}",
        *args,
        emb,
        k,
    )
    return [float(r["score"]) for r in rows]


async def compare_session(
    conn: Conn, settings: Settings, session_id: UUID, user_id: UUID, role: str, college: College | None
) -> dict[str, Any]:
    others = await conn.fetchval(
        "select count(distinct session_id) from public.resume_claim_records where role = $1 and user_id <> $2",
        role,
        user_id,
    )
    out: dict[str, Any] = {
        "others": int(others or 0),
        "relative": None,
        "college_relative": None,
        "peers": 0,
        "groups": [],
    }
    # College factor: the student's college against the colleges of past students for this role.
    keys = await conn.fetch(
        "select distinct on (session_id) college_tier, college_rank from public.resume_claim_records "
        "where role = $1 and user_id <> $2",
        role,
        user_id,
    )
    if out["others"] >= settings.resume_compare_min_interviews:
        out["college_factor"] = relative_college_factor(
            college, [college_key(r["college_tier"], r["college_rank"]) for r in keys]
        )
        out["college_factor_basis"] = "relative"
    else:
        out["college_factor"] = fixed_college_factor(college)
        out["college_factor_basis"] = "fixed"
    if out["others"] < settings.resume_compare_min_interviews:
        return out

    mine = await conn.fetch(
        "select score, embedding::text as emb from public.resume_claim_records "
        "where session_id = $1 and embedding is not null",
        session_id,
    )
    k = settings.resume_compare_neighbours
    tier = college.tier if college else "private"
    # Comparison groups: overall, your college, your tier, and each tier above yours.
    groups: list[tuple[str, str, list[Any]]] = [
        ("Similar projects overall", "role = $1 and user_id <> $2", [role, user_id])
    ]
    if college:
        groups.append(
            (
                f"Students from {college.name}",
                "role = $1 and user_id <> $2 and college = $3",
                [role, user_id, norm_college(college.name)],
            )
        )
    for t in TIERS[: TIERS.index(tier) + 1]:
        groups.append(
            (f"{TIER_LABEL[t]} students", "role = $1 and user_id <> $2 and college_tier = $3", [role, user_id, t])
        )
    results: dict[str, list[float]] = {g[0]: [] for g in groups}
    counts: dict[str, int] = {g[0]: 0 for g in groups}
    for r in mine:
        for label, where, args in groups:
            peers = await _peers(conn, where, args, r["emb"], k)
            min_needed = 1 if label == groups[0][0] else settings.resume_college_min_peers
            if len(peers) >= min_needed:
                p = percentile(float(r["score"]), peers)
                if p is not None:
                    results[label].append(p)
                    counts[label] += len(peers)
    for label, _, _ in groups:
        if results[label]:
            out["groups"].append(
                {
                    "label": label,
                    "percentile": round(sum(results[label]) / len(results[label]), 1),
                    "peers": counts[label],
                }
            )
    overall = results[groups[0][0]]
    if overall:
        out["relative"] = round(sum(overall) / len(overall), 1)
        out["peers"] = counts[groups[0][0]]
    if college and results.get(f"Students from {college.name}"):
        col = results[f"Students from {college.name}"]
        out["college_relative"] = round(sum(col) / len(col), 1)
    return out
