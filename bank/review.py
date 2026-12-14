"""Print verified variants side by side with their base problem, for human review.

    uv run python review.py --count 5 > ../docs/phases/phase-3-review.md
"""

from __future__ import annotations

import argparse

from mrbank.codegen import show_args
from mrbank.files import load_base, load_verified


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--slugs", nargs="*")
    args = ap.parse_args()
    bases = load_base()
    picks = [v for v in load_verified() if not args.slugs or v.candidate.base_slug in args.slugs]
    for vv in picks[: args.count]:
        c = vv.candidate
        b = bases[c.base_slug]
        print(f"## {c.title}  ({c.key})\n")
        print("| | Base problem | Variant |\n|---|---|---|")
        print(f"| Title | {b.title} | {c.title} |")
        print(f"| Twist | - | {c.twist_type}: {c.twist_summary} |")
        print(f"| Difficulty | {b.difficulty} | {c.difficulty} |")
        print(f"| Statement | {b.statement.strip()} | {c.statement.strip()} |")
        ex = "; ".join(f"{show_args(c.signature, e.args)} -> {e.output}" for e in c.examples)
        print(f"| Example | - | {ex} |")
        print(f"| Optimal | {b.core_idea} | {c.optimal_time}, {c.optimal_space} |\n")


if __name__ == "__main__":
    main()
