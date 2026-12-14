"""Generate variant candidates for base problems with the Claude API.

    uv run python generate_variants.py --dry-run                  # cost estimate, no API calls
    uv run python generate_variants.py --only two-sum --per-base 3
    uv run python generate_variants.py --limit 20                 # first 20 base problems
    uv run python generate_variants.py --retry-discarded          # one repair try for variants verify.py discarded

Two separate calls per variant (CLAUDE.md 8.1, step 2):
  1. the writer (strong model) writes the statement, reference solution, generator, validator,
     examples, tricky inputs, hints and follow-ups for one twist type;
  2. a second call sees only the statement, constraints, signature and example inputs and writes
     the brute force. Because it never sees the reference, a misreading of the statement in one
     of them shows up as a mismatch in verify.py instead of passing silently.

Output: candidates/<base-slug>.json (appended), out/generation_log.jsonl (tokens and cost per call).
Needs ANTHROPIC_API_KEY (or an `ant auth login` profile). Nothing generated here is trusted until
verify.py has run it in the sandbox.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

import yaml
from pydantic import BaseModel

from mrbank.files import CANDIDATES, OUT, load_base, load_candidates, write_json
from mrbank.schema import BaseProblem, Signature, TwistType, VariantCandidate

PROMPTS = Path(__file__).resolve().parent / "prompts"
WRITER_PROMPT = "variant_writer.v1.md"
BRUTE_PROMPT = "brute_writer.v1.md"
DEFAULT_MODEL = os.environ.get("LLM_MODEL_STRONG") or "claude-opus-5-5"

# USD per million tokens (input, output). Update from the pricing page when models change.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-fable-5-2": (8.0, 40.0),
}
# Rough tokens per call, measured on the pilot prompts; output includes thinking.
ESTIMATE = {"writer": (3_500, 9_000), "brute": (1_500, 2_500)}


# ---------------------------------------------------------------- what the model returns


class ExampleOut(BaseModel):
    args_json: str
    output_json: str
    explanation: str


class TrickyOut(BaseModel):
    args_json: str
    why_tricky: str


class FollowupOut(BaseModel):
    question: str
    key_points: list[str]


class WriterOut(BaseModel):
    key: str
    twist_summary: str
    title: str
    difficulty: Literal["easy", "medium", "hard"]
    statement: str
    constraints: list[str]
    signature: Signature
    compare: Literal["exact", "unordered", "float"]
    examples: list[ExampleOut]
    approach: str
    reference_solution: str
    input_generator: str
    input_validator: str
    tricky_inputs: list[TrickyOut]
    optimal_time: str
    optimal_space: str
    hints: list[str]
    followups: list[FollowupOut]


class BruteOut(BaseModel):
    brute_force: str
    ambiguities: list[str]


# ---------------------------------------------------------------- LLM wrapper


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class LLM(Protocol):
    def __call__(self, system: str, user: str, schema: type[BaseModel], effort: str) -> tuple[BaseModel, Usage]: ...


class GenerationError(RuntimeError):
    pass


def anthropic_llm(model: str) -> LLM:
    import anthropic

    client = anthropic.Anthropic(max_retries=4)

    def call(system: str, user: str, schema: type[BaseModel], effort: str) -> tuple[BaseModel, Usage]:
        # Server-side fallback: if the model declines (rare for this content), the API retries
        # on another model inside the same call instead of failing the variant.
        resp = client.beta.messages.parse(
            model=model,
            max_tokens=32_000,
            system=system,
            messages=[{"role": "user", "content": user}],
            thinking={"type": "adaptive"},
            output_config={"effort": effort},  # type: ignore[arg-type]
            output_format=schema,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        usage = Usage(input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens)
        if resp.stop_reason == "refusal":
            raise GenerationError("the model declined this request")
        if resp.stop_reason == "max_tokens":
            raise GenerationError("ran out of output tokens")
        if resp.parsed_output is None:
            raise GenerationError("no structured output")
        return resp.parsed_output, usage

    return call


# ---------------------------------------------------------------- one variant


def writer_prompt(base: BaseProblem, twist: TwistType, existing: list[VariantCandidate], feedback: str | None) -> str:
    parts = [
        "BASE PROBLEM",
        yaml.safe_dump(base.model_dump(exclude={"suggested_twists"}), sort_keys=False, allow_unicode=True),
        f"TWIST TYPE: {twist}",
        "",
        "EXISTING VARIANTS OF THIS BASE (don't repeat them):",
        *([f"- {c.key}: {c.twist_summary}" for c in existing] or ["- none yet"]),
    ]
    if feedback:
        parts += ["", "A PREVIOUS ATTEMPT AT THIS VARIANT FAILED AUTOMATIC VERIFICATION:", feedback,
                  "Fix the cause. Re-derive the examples by hand."]  # fmt: skip
    return "\n".join(parts)


def brute_prompt(w: WriterOut) -> str:
    inputs = "\n".join(f"- {e.args_json}" for e in w.examples)
    return (
        f"STATEMENT\n{w.statement}\n\nCONSTRAINTS\n" + "\n".join(w.constraints) + "\n\n"
        f"SIGNATURE\n{w.signature.model_dump_json()}\n\nEXAMPLE INPUTS\n{inputs}\n"
    )


def to_candidate(
    base: BaseProblem, twist: TwistType, w: WriterOut, brute: BruteOut, key: str | None = None
) -> VariantCandidate:
    def obj(s: str, what: str) -> Any:
        try:
            return json.loads(s)
        except json.JSONDecodeError as e:
            raise GenerationError(f"{what} is not valid JSON: {s[:120]}") from e

    return VariantCandidate.model_validate(
        {
            "key": key or (w.key if w.key.startswith(base.slug + "--") else f"{base.slug}--{w.key.split('--')[-1]}"),
            "base_slug": base.slug,
            "twist_type": twist,
            "twist_summary": w.twist_summary,
            "title": w.title,
            "difficulty": w.difficulty,
            "statement": w.statement,
            "constraints": w.constraints,
            "signature": w.signature.model_dump(),
            "compare": w.compare,
            "examples": [
                {"args": obj(e.args_json, "example args"), "output": obj(e.output_json, "example output"), "explanation": e.explanation}
                for e in w.examples
            ],
            "approach": w.approach,
            "reference_solution": w.reference_solution,
            "brute_force": brute.brute_force,
            "input_generator": w.input_generator,
            "input_validator": w.input_validator,
            "tricky_inputs": [{"args": obj(t.args_json, "tricky args"), "why_tricky": t.why_tricky} for t in w.tricky_inputs],
            "optimal_time": w.optimal_time,
            "optimal_space": w.optimal_space,
            "hints": w.hints,
            "followups": [f.model_dump() for f in w.followups],
            "source": "llm",
        }
    )


def cost(model: str, usage: Usage) -> float:
    pin, pout = PRICES.get(model, PRICES["claude-opus-5-5"])
    return (usage.input_tokens * pin + usage.output_tokens * pout) / 1_000_000


def generate_one(
    llm: LLM,
    model: str,
    base: BaseProblem,
    twist: TwistType,
    existing: list[VariantCandidate],
    log: Callable[[dict[str, Any]], None],
    feedback: str | None = None,
    key: str | None = None,
) -> VariantCandidate:
    writer_system = (PROMPTS / WRITER_PROMPT).read_text()
    brute_system = (PROMPTS / BRUTE_PROMPT).read_text()
    w, u1 = llm(writer_system, writer_prompt(base, twist, existing, feedback), WriterOut, "high")
    assert isinstance(w, WriterOut)
    log({"base": base.slug, "twist": twist, "call": "writer", "prompt": WRITER_PROMPT, **u1.model_dump(), "cost_usd": cost(model, u1)})
    b, u2 = llm(brute_system, brute_prompt(w), BruteOut, "medium")
    assert isinstance(b, BruteOut)
    log({"base": base.slug, "twist": twist, "call": "brute", "prompt": BRUTE_PROMPT, **u2.model_dump(), "cost_usd": cost(model, u2),
         "ambiguities": b.ambiguities})  # fmt: skip
    return to_candidate(base, twist, w, b, key)


# ---------------------------------------------------------------- CLI


def save(slug: str, items: list[VariantCandidate], folder: Path = CANDIDATES) -> None:
    """Merge into candidates/<slug>.json, replacing any candidate with the same key."""
    path = folder / f"{slug}.json"
    current = json.loads(path.read_text()) if path.exists() else []
    by_key = {c["key"]: c for c in current}
    for c in items:
        by_key[c.key] = c.model_dump(mode="json")
    write_json(path, list(by_key.values()))


def plan(bases: list[BaseProblem], per_base: int) -> list[tuple[BaseProblem, TwistType]]:
    return [(b, t) for b in bases for t in b.suggested_twists[:per_base]]


def main(argv: list[str] | None = None, llm: LLM | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="base problem slugs")
    ap.add_argument("--limit", type=int, help="first N base problems (in file order)")
    ap.add_argument("--skip-existing", action="store_true", help="skip base problems that already have candidates")
    ap.add_argument("--per-base", type=int, default=3, choices=(1, 2, 3, 4))
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--jobs", type=int, default=4, help="variants generated at once")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and a cost estimate, call nothing")
    ap.add_argument("--retry-discarded", action="store_true", help="regenerate variants verify.py discarded, with its failure messages")
    ap.add_argument("--max-cost", type=float, default=float(os.environ.get("BANK_MAX_COST_USD", "25")),
                    help="stop starting new variants once this much (USD) has been spent")  # fmt: skip
    args = ap.parse_args(argv)

    all_bases = load_base()
    bases = list(all_bases.values())
    if args.only:
        bases = [b for b in bases if b.slug in set(args.only)]
    if args.limit:
        bases = bases[: args.limit]
    existing: dict[str, list[VariantCandidate]] = {}
    for _, c in load_candidates():
        existing.setdefault(c.base_slug, []).append(c)
    if args.skip_existing:
        bases = [b for b in bases if b.slug not in existing]

    # (base, twist, feedback from a failed verification, key to keep when retrying)
    jobs: list[tuple[BaseProblem, TwistType, str | None, str | None]] = []
    if args.retry_discarded:
        report = json.loads((OUT / "verify_report.json").read_text())
        by_key = {c.key: c for cs in existing.values() for c in cs}
        for row in report["variants"]:
            old = by_key.get(row["key"])
            if row["status"] == "discarded" and old and old.source == "llm" and old.base_slug in {b.slug for b in bases}:
                jobs.append((all_bases[old.base_slug], old.twist_type, "\n".join(row["failures"][:5]), old.key))
    else:
        jobs = [(b, t, None, None) for b, t in plan(bases, args.per_base)]

    pin, pout = PRICES.get(args.model, PRICES["claude-opus-5-5"])
    per_variant = sum((i * pin + o * pout) / 1e6 for i, o in ESTIMATE.values())
    print(f"{len(jobs)} variants with {args.model}: about ${per_variant * len(jobs):.2f} (${per_variant:.3f} each, before discards)")
    if args.dry_run or not jobs:
        return 0

    call = llm or anthropic_llm(args.model)
    log_path = OUT / "generation_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    spent = 0.0

    def log(row: dict[str, Any]) -> None:
        nonlocal spent
        spent += float(row.get("cost_usd", 0))
        row = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "model": args.model, **row}
        with log_path.open("a") as f:
            f.write(json.dumps(row) + "\n")

    def work(job: tuple[BaseProblem, TwistType, str | None, str | None]) -> tuple[str, VariantCandidate | str]:
        base, twist, feedback, key = job
        if spent >= args.max_cost:
            return base.slug, f"skipped {twist}: cost cap ${args.max_cost} reached"
        err = ""
        for attempt in range(2):
            try:
                return base.slug, generate_one(call, args.model, base, twist, existing.get(base.slug, []), log, feedback, key)
            except (GenerationError, ValueError) as e:  # schema problems count as a failed attempt
                err = f"{twist}: {e}"
                if attempt == 0:
                    time.sleep(1)
        return base.slug, err

    made: dict[str, list[VariantCandidate]] = {}
    errors: list[str] = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for slug, result in pool.map(work, jobs):
            if isinstance(result, VariantCandidate):
                made.setdefault(slug, []).append(result)
                print(f"ok   {result.key}")
            else:
                errors.append(f"{slug}: {result}")
                print(f"FAIL {slug}: {result}")
    for slug, items in made.items():
        save(slug, items)
    print(f"\n{sum(len(v) for v in made.values())} candidates written, {len(errors)} failed, ${spent:.2f} spent.")
    print("Next: uv run python verify.py")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
