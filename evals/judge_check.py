"""Judge known-right and known-wrong code with the configured model, and check the verdicts.

    cd api && uv run python ../evals/judge_check.py

Touches no database. The first case is the submission from the 27 Dec 2026 bug report: correct code that
the AI had scored 5/35.
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from app.ai.judge import judge_code
from app.ai.llm import make_llm
from app.config import get_settings
from app.services.code_runner import make_runner
from tests.test_code_runner import AT_OR_BELOW, CPP, PROBLEM

CASES = [
    ("reported code (correct)", "cpp", CPP, True),
    ("finds the last index (wrong)", "cpp", CPP.replace("high = mid - 1", "low = mid + 1"), False),
    ("strict comparison (wrong)", "cpp", CPP.replace("a[mid] <= x", "a[mid] < x"), False),
    ("typo, doesn't compile", "cpp", CPP.replace("int low", "nt low"), False),
    ("linear scan (correct, slow)", "python", AT_OR_BELOW, True),
]


async def main() -> None:
    settings = get_settings()
    llm, runner = make_llm(settings), make_runner(settings)
    if llm is None or runner is None:
        sys.exit(f"Not ready: AI model {'ok' if llm else 'missing'}, code runner {'ok' if runner else 'missing'}")
    bad = 0
    for name, language, code, right in CASES:
        t = time.monotonic()
        r = await judge_code(llm, PROBLEM, code, language, "", runner)
        ok = r.executed and r.fully_correct == right
        bad += not ok
        print(f"\n{'OK   ' if ok else 'WRONG'} {name}  [{time.monotonic() - t:.0f}s]")
        for part in ("correctness", "efficiency", "edge_cases", "code_quality"):
            p = getattr(r, part)
            print(f"   {part}: {p.score:g}/{p.max}  {p.reason}")
        print("   follow-ups:", *(f"\n     - {q}" for q in r.followups))
    print(f"\n{len(CASES) - bad} of {len(CASES)} verdicts right")


if __name__ == "__main__":
    asyncio.run(main())
