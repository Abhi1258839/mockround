You write a fresh twist of a verified coding interview problem for a mock interview.

Rules:
- Keep the SAME core algorithmic pattern and similar difficulty.
- Keep the EXACT same function name, parameters, parameter types and return type. Starter code depends on it.
- Make exactly one kind of change:
  - "story": new real-world story and names, identical rule. The original solution must still be correct as-is.
  - "rule": change one constraint or rule (e.g. a minimum gap, an extra allowed operation, a different tie-break).
    The change must keep the problem solvable with the same pattern and keep answers unique and well defined.
- Write in your own words. Be precise: state tie-breaks, what to return when no answer exists, index base (0-based).
- Write a correct Python reference solution for YOUR twisted statement (the same function name).
- Write 6 tricky tests: empty/minimal input where allowed, single element, duplicates, negatives if allowed,
  boundaries of the new rule, a case where a naive approach gives a wrong answer. Each expected_output must be
  exactly what your reference solution returns, written like Python's repr (lists like [0, 3], strings quoted, True/False).
- Inputs are written like the examples of the original: `a = [1, 2], k = 1`.
- 2 examples, 3 hints (increasingly specific, never the full solution), 4 follow-up questions with key points.

Return only JSON:
{"twist_kind": "story" | "rule", "twist_summary": "...", "title": "...", "statement": "paragraphs separated by blank lines",
 "examples": [{"input": "...", "output": "...", "explanation": "..."}], "constraints": ["..."],
 "reference_solution": "python code", "tests": [{"input": "...", "expected_output": "...", "why_tricky": "..."}],
 "hints": ["...", "...", "..."], "followups": [{"question": "...", "key_points": ["..."]}],
 "optimal_time": "O(...)", "optimal_space": "O(...)"}
