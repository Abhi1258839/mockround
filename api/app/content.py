"""Role and topic content from /content (CLAUDE.md section 9). Loaded once and cached."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings


@dataclass(frozen=True)
class Level:
    question: str
    nudge: str
    key_points: tuple[str, ...]


@dataclass(frozen=True)
class Topic:
    subject: str
    topic: str
    levels: tuple[Level, ...]


@dataclass(frozen=True)
class Role:
    id: str
    label: str
    subjects: dict[str, float]


TIERS = ("iit", "nit", "iiit", "govt", "private")  # best first
TIER_LABEL = {"iit": "IIT", "nit": "NIT", "iiit": "IIIT", "govt": "government college", "private": "private college"}


@dataclass(frozen=True)
class College:
    name: str
    tier: str
    nirf_rank: int | None


@dataclass(frozen=True)
class Content:
    roles: dict[str, Role]
    topics: dict[str, list[Topic]]  # subject -> topics
    sample_resume: dict[str, Any]
    colleges: tuple[College, ...] = ()

    def college(self, name: str | None) -> College | None:
        """The listed college for a typed name (case/spacing ignored). Unlisted names count as private, unranked."""
        key = " ".join((name or "").lower().split())
        if not key:
            return None
        for c in self.colleges:
            if " ".join(c.name.lower().split()) == key:
                return c
        return College(name=" ".join((name or "").split()), tier="private", nirf_rank=None)

    def role(self, role_id: str) -> Role | None:
        return self.roles.get(role_id)

    def topics_for_role(self, role_id: str) -> list[Topic]:
        """The first topic of each subject for the role, in subject order."""
        role = self.roles[role_id]
        return [self.topics[s][0] for s in role.subjects if self.topics.get(s)]

    def find_topic(self, subject: str, topic: str) -> Topic | None:
        return next((t for t in self.topics.get(subject, []) if t.topic == topic), None)


def load_content(directory: Path) -> Content:
    roles_doc = yaml.safe_load((directory / "roles.yaml").read_text())
    roles = {
        r["id"]: Role(id=r["id"], label=r["label"], subjects={str(k): float(v) for k, v in r["subjects"].items()})
        for r in roles_doc["roles"]
    }
    topics: dict[str, list[Topic]] = {}
    for path in sorted((directory / "topics").glob("*.yaml")):
        doc = yaml.safe_load(path.read_text())
        subject = doc["subject"]
        topics[subject] = [
            Topic(
                subject=subject,
                topic=t["topic"],
                levels=tuple(
                    Level(question=lv["question"], nudge=lv["nudge"], key_points=tuple(lv["key_points"]))
                    for lv in t["levels"]
                ),
            )
            for t in doc["topics"]
        ]
    sample = yaml.safe_load((directory / "sample_resume.yaml").read_text())
    colleges: tuple[College, ...] = ()
    if (directory / "colleges.yaml").exists():
        doc = yaml.safe_load((directory / "colleges.yaml").read_text())
        colleges = tuple(College(c["name"], c["tier"], c.get("nirf_rank")) for c in doc["colleges"])
    return Content(roles=roles, topics=topics, sample_resume=sample, colleges=colleges)


@lru_cache
def get_content() -> Content:
    return load_content(get_settings().content_dir)
