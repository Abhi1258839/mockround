"""Reading and writing the bank's files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import TypeAdapter

from .schema import BaseProblem, VariantCandidate, VerifiedVariant

ROOT = Path(__file__).resolve().parent.parent
BASE_FILE = ROOT / "base_problems.yaml"
CANDIDATES = ROOT / "candidates"
OUT = ROOT / "out"
VERIFIED = OUT / "verified"


def load_base(path: Path = BASE_FILE) -> dict[str, BaseProblem]:
    raw = yaml.safe_load(path.read_text()) or []
    problems = TypeAdapter(list[BaseProblem]).validate_python(raw)
    out: dict[str, BaseProblem] = {}
    for p in problems:
        if p.slug in out:
            raise ValueError(f"duplicate base problem slug {p.slug}")
        out[p.slug] = p
    return out


def read_any(path: Path) -> Any:
    text = path.read_text()
    return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)


def load_candidates(folder: Path = CANDIDATES, only: set[str] | None = None) -> list[tuple[Path, VariantCandidate]]:
    """Every candidate in candidates/*.yaml|*.json. Raises with the file name on a schema error."""
    out: list[tuple[Path, VariantCandidate]] = []
    for path in sorted([*folder.glob("*.yaml"), *folder.glob("*.json")]):
        raw = read_any(path) or []
        for i, item in enumerate(raw):
            try:
                c = VariantCandidate.model_validate(item)
            except ValueError as e:
                raise ValueError(f"{path.name} item {i + 1}: {e}") from e
            if only is None or c.base_slug in only:
                out.append((path, c))
    return out


def load_candidates_lenient(
    folder: Path = CANDIDATES, only: set[str] | None = None
) -> tuple[list[VariantCandidate], list[tuple[str, str, str]]]:
    """Like load_candidates, but a candidate that breaks the schema is returned as (key, base, error)
    instead of stopping the run, so verify.py can count it as discarded."""
    good: list[VariantCandidate] = []
    bad: list[tuple[str, str, str]] = []
    for path in sorted([*folder.glob("*.yaml"), *folder.glob("*.json")]):
        try:
            raw = read_any(path) or []
        except (yaml.YAMLError, json.JSONDecodeError) as e:
            bad.append((f"{path.stem}#file", path.stem, f"file does not parse: {str(e).splitlines()[0]}"))
            continue
        for i, item in enumerate(raw):
            base = str(item.get("base_slug", path.stem)) if isinstance(item, dict) else path.stem
            if only is not None and base not in only:
                continue
            try:
                good.append(VariantCandidate.model_validate(item))
            except ValueError as e:
                key = str(item.get("key", f"{path.stem}#{i + 1}")) if isinstance(item, dict) else f"{path.stem}#{i + 1}"
                msg = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in getattr(e, "errors", lambda: [])())
                bad.append((key, base, f"schema: {msg or e}"))
    return good, bad


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def load_verified(folder: Path = VERIFIED) -> list[VerifiedVariant]:
    out: list[VerifiedVariant] = []
    for path in sorted(folder.glob("*.json")):
        out += TypeAdapter(list[VerifiedVariant]).validate_python(json.loads(path.read_text()))
    return out
