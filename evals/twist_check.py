"""Write live twists of one verified problem with the configured model and show what the check decided.

    cd api && uv run python ../evals/twist_check.py [how many, default 4]

Touches no database. A rejected twist is fine (the student gets the verified problem); read the accepted
ones and make sure the examples follow the statement.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.ai.llm import LLMError, make_llm  # noqa: E402
from app.ai.twist import make_twist  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.services.code_runner import make_runner  # noqa: E402


async def main() -> None:
    settings = get_settings()
    llm, runner = make_llm(settings), make_runner(settings)
    if llm is None or runner is None:
        sys.exit(f"Not ready: AI model {'ok' if llm else 'missing'}, code runner {'ok' if runner else 'missing'}")
    bank = json.loads((ROOT / "bank/out/verified/first-occurrence.json").read_text(encoding="utf-8"))
    v = next(x for x in bank if x["candidate"]["key"] == "first-occurrence--descending")
    c, sig = v["candidate"], v["candidate"]["signature"]

    def text(args: dict[str, object]) -> str:
        return ", ".join(f"{p['name']} = {json.dumps(args[p['name']])}" for p in sig["params"])

    variant = {
        **c,
        "constraints": "\n".join(c["constraints"]),
        "examples": [{"input": text(e["args"]), "output": json.dumps(e["output"])} for e in c["examples"]],
        "tricky_inputs": [
            {"input": text(t["args"]), "expected_output": json.dumps(want), "args": t["args"]}
            for t, want in zip(c["tricky_inputs"], v["verification"]["tricky_expected"], strict=True)
        ],
        "starter_code": {"python": "def first_index_desc(a: list[int], x: int) -> int:\n    pass\n"},
    }
    accepted = 0
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    for n in range(count):
        t = time.monotonic()
        try:
            out = await make_twist(llm, variant, runner, settings.twist_rule_changes)
        except LLMError as e:
            print(f"\n#{n + 1} AI error after {time.monotonic() - t:.0f}s: {e}")
            continue
        accepted += out.passed
        took = time.monotonic() - t
        late = "  TOO SLOW for TWIST_BUDGET_SECONDS" if took > settings.twist_budget_seconds else ""
        print(f"\n#{n + 1} {'ACCEPTED' if out.passed else 'REJECTED'} [{took:.0f}s]{late} {out.reason}")
        if out.twist:
            print(f"   ({out.twist.twist_kind}) {out.twist.statement}")
            for e in out.twist.examples:
                print(f"   example: {e.input} -> {e.output}")
            for x in out.twist.tests if out.passed else []:
                print(f"   test:    {x.input} -> {x.expected_output}")
        for m in out.mismatches[:4]:
            print(f"   disagree: {m}")
    print(f"\n{accepted} of {count} accepted")


if __name__ == "__main__":
    asyncio.run(main())
