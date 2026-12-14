"""Round 3 helpers. Phase 2: ladder questions come from templates; Phase 5 generates them per claim."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.schemas import ParsedResume, ResumeClaim, ResumeExperience, ResumeProject

MAX_CLAIMS = 2


def ladder_questions(project: ResumeProject, skills: list[str]) -> list[str]:
    """One question per step: What, Your part, Why, Trade-offs, Scale, Failure, Check."""
    main = project.stack[0] if project.stack else "your main technology"
    check_skill = next((s for s in project.stack if s in skills), None) or (skills[0] if skills else main)
    return [
        f"Tell me about {project.name}. What does it do?",
        "Which parts did you build yourself?",
        f"Why did you choose {main}?",
        f"What did choosing {main} cost you compared with the alternatives?",
        "What breaks first if you have 10 times the users or data?",
        f"What went wrong while you were building {project.name}?",
        f"Quick check on {check_skill}: explain one concept from it you actually used here, and why it mattered.",
    ]


def parsed_resume_from(doc: dict[str, Any], file_name: str, uploaded_at: datetime | None) -> ParsedResume:
    days = (datetime.now(UTC) - uploaded_at).days if uploaded_at else 0
    projects = [
        ResumeProject(
            id=str(p.get("id") or p["name"].lower().replace(" ", "-")),
            name=p["name"],
            summary=p.get("summary") or ", ".join(p.get("claims", [])[:1]) or "",
            stack=list(p.get("stack", [])),
        )
        for p in doc.get("projects", [])
    ]
    return ParsedResume(
        file_name=file_name,
        uploaded_days_ago=max(0, days),
        projects=projects,
        skills=list(doc.get("skills", [])),
        experience=[ResumeExperience(**e) for e in doc.get("experience", [])],
    )


def claims_for(resume: ParsedResume) -> list[ResumeClaim]:
    return [
        ResumeClaim(project_id=p.id, questions=ladder_questions(p, resume.skills)) for p in resume.projects[:MAX_CLAIMS]
    ]
