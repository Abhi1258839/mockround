# Phase 5 — Rounds 2 and 3 (CS fundamentals and resume deep-dive)

## What was built

| Piece | File | What it does |
|---|---|---|
| Topic content | `content/topics/{dsa,oop,dbms,os,cn}.yaml` | 10 topics each, 4 depth levels, question + nudge + key points. **Needs your review.** |
| Round 2 | `api/app/services/round2.py`, `api/app/ai/fundamentals.py` | Picks topics, rewrites questions fresh, judges every answer 0–10, decides deeper / nudge / move on, scores topics and the round, updates `topic_scores`. |
| Resume reading | `api/app/services/resumes.py`, `api/app/ai/resume_ai.py` | PDF → text (`pypdf`) → Gemini → projects, skills, claims. Contact details removed. |
| Correction screen | `web/app/(main)/resume/page.tsx` | Edit projects (name, what it does, type, stack, what you built), skills, and college. |
| Round 3 | `api/app/services/round3.py` | 7-step ladder on up to 4 claims; interviewer per answer; judge per claim in the background. |
| Comparison | `api/app/services/compare.py` | Anonymised record per judged claim, pgvector similarity search, percentile vs similar projects and vs your college. |
| One endpoint | `POST /sessions/{id}/talk` | start / answer / skip / end for both rounds. |
| Screens | `fundamentals/page.tsx`, `resume/page.tsx`, setup, scorecard | Server-driven chat; scorecard shows rubric vs comparison for Round 3. |
| DB | `supabase/migrations/20261217000001_rounds_2_3.sql` | Resume parse columns, pgvector, `resume_claim_records`. |

## One real request, end to end (Round 2 answer)

1. You type an answer. The browser shows it at once and calls `POST /sessions/{id}/talk {action: "answer"}`.
2. The server reads the round state from `rounds.details` (topic, level, nudged or not) and the question asked.
3. The judge (strong model) gets the question, the level's key points and your answer, and returns a score 0–10. This is a separate call from the interviewer.
4. Rules in code: 6 or more → next level; below 6 → one nudge, then move on; more than ~3 minutes on the topic → move on. Moving on starts the next subject with one fast-model call that rewrites its 4 questions.
5. Both lines are saved to `turns`, the state is saved, and the whole session view comes back. The page just shows it.

## Round 3 scoring, simply

- **Absolute (50%)**: the judge scores each claim on ownership, depth, clarity, honesty (25 each). Average over claims.
- **Relative (50%)**: each judged claim is saved without names or resume text: project type, stack, what you claimed to build, college, score, reason, and an embedding (a list of 768 numbers that captures what the project is like). We find the 20 most similar past projects for your role and see what share of them you beat.
- **College factor (15%, configurable)**: your college (tier IIT > NIT > IIIT > government > private, then NIRF rank) ranked against the colleges of past students for your role; a fixed scale until there's enough data. Shown as its own line, e.g. "College factor 12/15". Your answers are the other 85%.
- Your answers are also compared within your college, your tier and each tier above ("IIT students: top 30%").
- Until 50 other interviews exist for the role, the relative half is hidden and Round 3 = absolute only. The scorecard says how many there are so far.

## Run and test

```
cd api && uv run pytest        # 53 tests, LLM mocked; DB tests need Postgres with pgvector
uv run ruff check . && uv run mypy app tests
cd ../web && npm test && npm run build
```

**Before it works live (one step in Supabase):** Supabase → SQL Editor → New query → paste all of `supabase/migrations/20261217000001_rounds_2_3.sql` → Run. It switches on pgvector itself. Render redeploys on merge; no new keys are needed (it uses the same `GEMINI_API_KEY`).

## What breaks at scale, and the fix

- **Free-tier quota**: Round 2 ≈ 20 calls, Round 3 ≈ 15 calls + 1 embedding per claim. With Round 1 that's ~70 calls per full interview. Fix: paid tier or per-user limits.
- **Background tasks in the API process** (resume parsing, claim judging): a restart loses them. Parsing shows "took too long" and can be retried; claim judging is redone when the round closes. Fix: Celery worker.
- **Comparison queries**: one vector search per claim (two with college). HNSW index keeps it fast to millions of rows.
- **Early comparison bias**: the first students set the bar. The 50-interview gate and 50/50 split limit it; Phase 8 calibration checks it.

## 5 interview questions

**1. Why does Round 2 use a separate judge call for every answer instead of letting the interviewer decide?**
The interviewer is conversational and sees the flow of the chat; it tends to be generous. The judge sees only the question, the fixed key points and the answer, so the score is comparable across students. The server, not either model, decides what happens next from the score.

**2. How do you make questions fresh but scores comparable?**
The topic list and key points per level are fixed in YAML. Only the wording is generated (one call per topic). The judge scores against the fixed key points, so two students asked differently worded questions are still graded on the same content.

**3. What is the "RAG" in Round 3, and why pgvector?**
Each judged claim becomes a record with an embedding of its anonymised summary. For a new claim we embed it and retrieve the nearest past claims for the same role with a cosine-distance query on an HNSW index, then compute a percentile. pgvector keeps it in the Postgres we already have: no extra service, and row-level security keeps the table server-only.

**4. How do you protect privacy in the comparison?**
Records store no names, emails, phone numbers, links or raw resume text (scrubbed in code and in prompts); the table has RLS on and no grants to browser roles; other students only ever see their own percentile. College is optional and entered by the student with a clear note.

**5. What happens if Gemini is down mid-interview?**
Round 2: if the question rewrite fails, the YAML questions are used; if the judge fails, the request returns a clear "AI is busy" error and the answer isn't recorded, so the student can resend it. Round 3: the interviewer call works the same way; a failed background judgement is redone when the round closes.
