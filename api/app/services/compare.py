"""Round 3 comparison ("RAG" over past judged claims). Server-only; other students never see records.

Each judged Round 3 claim is stored as an anonymised record: role, college (student-entered), project
type, stack, claimed ownership, the judge's score and reason, and an embedding of the anonymised
project summary. To score a new claim relatively we retrieve the most similar past claims for the same
role (pgvector cosine distance) and take the student's percentile among them; the same is done within
their college. Nothing is shown until enough interviews exist for the role (configurable).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from app.config import Settings
from app.db.pool import Conn

DIST = "operator(extensions.<=>)"


def vector_literal(v: Sequence[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def percentile(mine: float, peers: Sequence[float]) -> float | None:
    """Share of peers scoring below (ties count half), 0-100."""
    if not peers:
        return None
    below = sum(1 for p in peers if p < mine)
    equal = sum(1 for p in peers if p == mine)
    return round((below + 0.5 * equal) / len(peers) * 100, 1)


def combine(absolute: float, relative: float | None) -> float:
    """Round 3 = 50% absolute (rubric) + 50% relative, or absolute only while the comparison is hidden."""
    return round(absolute if relative is None else 0.5 * absolute + 0.5 * relative, 1)


def norm_college(college: str | None) -> str | None:
    c = " ".join((college or "").lower().split())
    return c or None


async def store_record(
    conn: Conn,
    session_id: UUID,
    user_id: UUID,
    claim_index: int,
    role: str,
    college: str | None,
    claim: dict[str, Any],
    score: float,
    reason: str,
    embedding: Sequence[float] | None,
) -> None:
    await conn.execute(
        "insert into public.resume_claim_records (session_id, user_id, claim_index, role, college, project_type, "
        "stack, ownership, score, reason, embedding) values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11::extensions.vector) "
        "on conflict (session_id, claim_index) do nothing",
        session_id,
        user_id,
        claim_index,
        role,
        norm_college(college),
        claim.get("type") or "",
        list(claim.get("stack") or []),
        claim.get("ownership") or "",
        score,
        reason,
        vector_literal(embedding) if embedding else None,
    )


async def compare_session(
    conn: Conn, settings: Settings, session_id: UUID, user_id: UUID, role: str, college: str | None
) -> dict[str, Any]:
    others = await conn.fetchval(
        "select count(distinct session_id) from public.resume_claim_records where role = $1 and user_id <> $2",
        role,
        user_id,
    )
    out: dict[str, Any] = {"others": int(others or 0), "relative": None, "college_relative": None, "peers": 0}
    if out["others"] < settings.resume_compare_min_interviews:
        return out
    mine = await conn.fetch(
        "select score, embedding::text as emb from public.resume_claim_records "
        "where session_id = $1 and embedding is not null",
        session_id,
    )
    rel: list[float] = []
    col: list[float] = []
    peers_seen = 0
    c = norm_college(college)
    for r in mine:
        peers = await conn.fetch(
            f"select score from public.resume_claim_records where role = $1 and user_id <> $2 "
            f"and embedding is not null order by embedding {DIST} $3::extensions.vector limit $4",
            role,
            user_id,
            r["emb"],
            settings.resume_compare_neighbours,
        )
        p = percentile(float(r["score"]), [float(x["score"]) for x in peers])
        if p is not None:
            rel.append(p)
            peers_seen += len(peers)
        if c:
            cpeers = await conn.fetch(
                f"select score from public.resume_claim_records where role = $1 and user_id <> $2 and college = $3 "
                f"and embedding is not null order by embedding {DIST} $4::extensions.vector limit $5",
                role,
                user_id,
                c,
                r["emb"],
                settings.resume_compare_neighbours,
            )
            if len(cpeers) >= settings.resume_college_min_peers:
                cp = percentile(float(r["score"]), [float(x["score"]) for x in cpeers])
                if cp is not None:
                    col.append(cp)
    if rel:
        out["relative"] = round(sum(rel) / len(rel), 1)
        out["peers"] = peers_seen
    if col:
        out["college_relative"] = round(sum(col) / len(col), 1)
    return out
