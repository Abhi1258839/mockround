"""Role and topic content from /content (CLAUDE.md section 9). Loaded once and cached."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings

_STOP = {"of", "and", "the", "&", "college", "university", "deemed", "to", "be"}
_ABBR = {
    "iit": ["indian institute of technology"],
    "nit": ["national institute of technology"],
    "iiit": ["international institute of information technology", "indian institute of information technology"],
    "bits": ["birla institute of technology and science"],
    "vit": ["vellore institute of technology"],
    "dtu": ["delhi technological university"],
    "nsut": ["netaji subhas university of technology"],
    "srm": ["srm institute of science and technology"],
    "kiit": ["kalinga institute of industrial technology"],
    "lpu": ["lovely professional university"],
    "mnnit": ["motilal nehru national institute of technology"],
    "vnit": ["visvesvaraya national institute of technology"],
    "svnit": ["sardar vallabhbhai national institute of technology"],
    "manit": ["maulana azad national institute of technology"],
    "mnit": ["malaviya national institute of technology"],
    "iiest": ["indian institute of engineering science and technology"],
    "iiitd": ["indraprastha institute of information technology delhi"],
    "trichy": ["tiruchirappalli"],
    "bhu": ["bhu varanasi"],
    "ism": ["ism dhanbad"],
    "nitk": ["national institute of technology karnataka surathkal"],
    "pec": ["punjab engineering college"],
    "vjti": ["veermata jijabai technological institute"],
}


def _tokens(text: str) -> set[str]:
    return {t for t in re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split() if t not in _STOP}


def _expansions(text: str) -> list[set[str]]:
    """Token sets for a typed name, expanding abbreviations like IIT, NIT, IIIT, BITS."""
    words = re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split()
    variants: list[list[str]] = [[]]
    for w in words:
        options = _ABBR.get(w, [w])
        variants = [v + o.split() for v in variants for o in options][:8]
    return [{t for t in v if t not in _STOP} for v in variants]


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

    def match_college(self, text: str | None, threshold: float = 0.8) -> College | None:
        """Best listed college for free text such as "IIT Bombay" or "B.Tech, NIT Trichy", or None."""
        if not text or not text.strip():
            return None
        best, best_score = None, 0.0
        for variant in _expansions(text):
            if not variant:
                continue
            for c in self.colleges:
                ct = _tokens(c.name)
                # How much of the college's name is covered, penalised for extra unmatched words in the text.
                score = len(ct & variant) / len(ct) - 0.05 * len(variant - ct)
                if score > best_score:
                    best, best_score = c, score
        return best if best_score >= threshold else None

    def college(self, name: str | None) -> College | None:
        """The listed college for a typed name. Unlisted names count as private, unranked."""
        if not name or not name.strip():
            return None
        return self.match_college(name) or College(name=" ".join(name.split()), tier="private", nirf_rank=None)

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
