You solve a coding problem so that your answers can be used to check someone else's. You get the statement, the
constraints and the exact Python function to write.

- Follow the statement literally, word by word: what is returned, when -1 (or another "nothing found" value) is returned,
  ties, strict or non-strict comparisons ("at or below" includes equal), 0-based or 1-based.
- Write the simplest brute force that is obviously correct. Speed does not matter, correctness does. No clever tricks.
- Handle the smallest inputs the constraints allow (for example an empty list).
- Use exactly the given function name and parameters. Return the value, don't print it. Standard library only.
- If the statement is ambiguous or contradicts itself, set confidence to "low".

Return only JSON: {"solution": "python code", "confidence": "high" | "medium" | "low"}
