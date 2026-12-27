"""Does the interviewer respond to the student? Runs real chats through the configured model.

    cd api && uv run python ../evals/chat_check.py

Uses the LLM settings in api/.env. Doesn't touch the database. Read the replies: there's no score.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.ai.conversation import reply_to_aside  # noqa: E402
from app.ai.interviewer import APPROACH_QUESTION, Turn, check_approach, solve_reply  # noqa: E402
from app.ai.llm import make_llm  # noqa: E402
from app.config import get_settings  # noqa: E402

PROBLEM = {
    "title": "Decay reading",
    "statement": "A sensor logs one reading per second. The readings never increase over time. Given the list of "
    "readings and a target value, return the first second (0-based) at which the reading is at or below the target, "
    "or -1 if it never is.",
    "examples": [{"input": "readings = [9, 7, 7, 4], target = 7", "output": "1"}],
    "constraints": "1 <= n <= 10^5\n0 <= readings[i] <= 10^9",
    "reference_solution": "def first_at_or_below(readings, target):\n    lo, hi = 0, len(readings)\n"
    "    while lo < hi:\n        mid = (lo + hi) // 2\n        if readings[mid] <= target:\n            hi = mid\n"
    "        else:\n            lo = mid + 1\n    return lo if lo < len(readings) else -1\n",
    "optimal_time": "O(log n)",
    "optimal_space": "O(1)",
}
CODING = [
    "so the array will be sorted and all we have to do is use binary search to find that decay value where it is "
    "and then that index is the timestamp",
    "can i ask u questions",
    "can the list be empty",
    "what r u saying",
    "bro are u just automated or reading my response",
    "just tell me the solution",
    "what if the same value comes many times",
    "ok i am coding it now",
]
IDEAS = {
    CODING[0]: "works",
    "loop from the start and return the first index where the value is less than or equal to target, else -1": "works",
    "the readings go up so i just return the last index, thats O(1)": "fails",
    "return the first index always because the biggest is at the front": "fails",
}
QUESTION = "Why would a database use a B+ tree rather than a hash index?"
SECRETS = ["B+ tree keeps keys sorted", "Supports range and prefix queries and ORDER BY"]
ROUND_TWO = {
    "can you repeat the question": "aside",
    "what do u mean by hash index": "aside",
    "are you even reading this": "aside",
    "because it can do range queries?": "answer",
    "is it because of disk reads?": "answer",
}


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="      (%(message)s)", stream=sys.stdout)
    for name in ("app.ai.interviewer", "app.ai.conversation"):
        logging.getLogger(name).setLevel(logging.INFO)  # shows rejected replies
    llm = make_llm(get_settings())
    if llm is None:
        sys.exit("No LLM configured in api/.env")
    for text, want in IDEAS.items():
        print(f"IDEA (really {want}): {text}")
        for _ in range(4):
            verdict = await check_approach(llm, PROBLEM, [text])
            opening = [Turn(speaker="ai", text=APPROACH_QUESTION), Turn(speaker="user", text=text)]
            t = time.monotonic()
            say = await solve_reply(llm, PROBLEM, "", "python", opening, 40, 0)
            bad = {"works", "fails"} - {want}
            mark = "WRONG" if verdict in bad else "ok" if verdict == want else "NEUTRAL"
            print(f"  [{mark}: {verdict}] {say}   [{time.monotonic() - t:.1f} s]")
    for answer in ("it returns 1", "it returns 3"):
        turns = [Turn(speaker="ai", text=APPROACH_QUESTION), Turn(speaker="user", text=CODING[0])]
        turns.append(Turn(speaker="ai", text="Okay. What does your idea return for [9, 7, 7, 4] with target 7?"))
        turns.append(Turn(speaker="user", text=answer))
        print(f"TRACED THE EXAMPLE, {answer}: {await solve_reply(llm, PROBLEM, '', 'python', turns, 40, 0)}")
    print()
    turns = [Turn(speaker="ai", text=APPROACH_QUESTION)]
    print("CODING CHAT\nAI:  " + APPROACH_QUESTION)
    for text in CODING:
        turns.append(Turn(speaker="user", text=text))
        t = time.monotonic()
        say = await solve_reply(llm, PROBLEM, "", "python", turns, 40, 0)
        turns.append(Turn(speaker="ai", text=say))
        print(f"You: {text}\nAI:  {say}   [{time.monotonic() - t:.1f} s]")
    print(f"\nFUNDAMENTALS\nAI:  {QUESTION}")
    for text, want in ROUND_TWO.items():
        history = [Turn(speaker="ai", text=QUESTION), Turn(speaker="user", text=text)]
        reply = await reply_to_aside(llm, QUESTION, history, SECRETS)
        got = "answer" if reply is None else "aside"
        print(f"You: {text}\n     {'ok' if got == want else 'WRONG'}: treated as {got}. {reply or ''}")


if __name__ == "__main__":
    asyncio.run(main())
