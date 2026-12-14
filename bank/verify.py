"""Verify every candidate variant in a Docker sandbox and write the ones that pass to out/verified/.

    uv run python verify.py                 # all candidates
    uv run python verify.py --only pair-sum # one base problem
    uv run python verify.py --jobs 8

For each candidate (CLAUDE.md 8.1, step 3): ~300 random inputs (80% small, 20% medium) plus the
examples and tricky inputs, reference vs brute force, identical outputs required; inputs must
pass the variant's own constraint checker; the reference must finish quickly on max-size inputs;
the examples in the statement must show the right outputs. The tricky inputs' expected outputs
come from the reference solution, never from the author. Any failure discards the variant.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from mrbank import sandbox
from mrbank.files import OUT, VERIFIED, load_base, load_candidates_lenient, write_json
from mrbank.schema import BaseProblem, VariantCandidate, Verification, VerifiedVariant

LEVEL = {"easy": 0, "medium": 1, "hard": 2}


def static_checks(c: VariantCandidate, bases: dict[str, BaseProblem]) -> list[str]:
    """Checks that don't need to run any code."""
    problems: list[str] = []
    base = bases.get(c.base_slug)
    if base is None:
        return [f"unknown base problem {c.base_slug}"]
    if abs(LEVEL[c.difficulty] - LEVEL[base.difficulty]) > 1:
        problems.append(f"difficulty {c.difficulty} is too far from the base problem's {base.difficulty}")
    if len({h.strip().lower() for h in c.hints}) < 3:
        problems.append("hints repeat each other")
    if c.statement.strip() == base.statement.strip():
        problems.append("statement is identical to the base problem (no twist)")
    return problems


def seed_for(key: str) -> int:
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)


def fingerprint(c: VariantCandidate) -> str:
    return hashlib.sha256(c.model_dump_json().encode()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="base problem slugs to verify")
    ap.add_argument("--jobs", type=int, default=4, help="containers to run at once")
    ap.add_argument("--random-cases", type=int, default=sandbox.RANDOM_CASES)
    ap.add_argument(
        "--unsafe-local",
        action="store_true",
        help="run without Docker. Only for code you wrote yourself: generated code must run in the sandbox.",
    )
    args = ap.parse_args(argv)

    bases = load_base()
    only = set(args.only) if args.only else None
    candidates, broken = load_candidates_lenient(only=only)
    if not candidates and not broken:
        print("no candidates found")
        return 1
    keys = Counter(c.key for c in candidates)
    if dupes := [k for k, n in keys.items() if n > 1]:
        print(f"duplicate variant keys: {dupes}")
        return 1

    if args.unsafe_local:
        print("WARNING: --unsafe-local runs candidate code without the sandbox.")
        runner = sandbox.run_local
    else:
        if not sandbox.docker_available():
            print("Docker isn't running. Start Docker, or run this in CI (see .github/workflows/bank.yml).")
            return 2
        sandbox.ensure_image()
        runner = sandbox.run_docker

    # Keep the old verified_at for variants that haven't changed, so re-runs don't churn the files.
    previous: dict[str, tuple[str, str]] = {}
    for path in VERIFIED.glob("*.json"):
        for item in json.loads(path.read_text()):
            vv = VerifiedVariant.model_validate(item)
            previous[vv.candidate.key] = (fingerprint(vv.candidate), vv.verified_at)

    def verify_one(c: VariantCandidate) -> Verification:
        problems = static_checks(c, bases)
        if problems:
            return Verification(ok=False, failures=problems)
        return runner(sandbox.build_job(c, seed_for(c.key), args.random_cases))

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(verify_one, candidates))

    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    by_base: dict[str, list[dict[str, object]]] = {}
    report_rows = []
    for c, v in zip(candidates, results, strict=True):
        status = "verified" if v.ok else "discarded"
        report_rows.append({"key": c.key, "status": status, "source": c.source, "failures": v.failures,
                            "random_cases": v.random_cases, "max_size_ms": v.max_size_ms})  # fmt: skip
        mark = "ok  " if v.ok else "FAIL"
        print(f"{mark} {c.key:55} {v.random_cases:4} random  {v.max_size_ms or 0:7.1f} ms max")
        for f in v.failures:
            print(f"       - {f}")
        if v.ok:
            fp, at = previous.get(c.key, ("", now))
            vv = VerifiedVariant(candidate=c, verification=v, verified_at=at if fp == fingerprint(c) else now)
            by_base.setdefault(c.base_slug, []).append(vv.model_dump(mode="json"))

    # Rewrite out/verified for the base problems we just checked.
    checked = {c.base_slug for c in candidates}
    for slug in checked:
        path = VERIFIED / f"{slug}.json"
        if slug in by_base:
            write_json(path, by_base[slug])
        elif path.exists():
            path.unlink()

    for key, _base, err in broken:
        report_rows.append({"key": key, "status": "discarded", "source": "?", "failures": [err], "random_cases": 0, "max_size_ms": None})
        print(f"FAIL {key:55} (schema)\n       - {err}")
    results += [Verification(ok=False, failures=[err]) for _, _, err in broken]
    checked_bases = {c.base_slug for c in candidates} | {b for _, b, _ in broken}
    ok = sum(1 for v in results if v.ok)
    summary = {
        "checked": len(results),
        "verified": ok,
        "discarded": len(results) - ok,
        "discard_rate": round((len(results) - ok) / len(results), 3),
        "base_problems": len(checked_bases),
        "sandbox": "local (unsafe)" if args.unsafe_local else f"docker {sandbox.IMAGE}",
        "random_cases_per_variant": args.random_cases,
        "ran_at": now,
    }
    report_path = OUT / ("verify_report.json" if only is None else "verify_report.partial.json")
    write_json(report_path, {"summary": summary, "variants": report_rows})
    print(f"\n{ok}/{len(results)} verified, {len(results) - ok} discarded. Report: {report_path.relative_to(Path.cwd()) if report_path.is_relative_to(Path.cwd()) else report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
