# Phase 3: Problem bank

## What was built

The problem bank is the set of coding problems that Round 1 uses. It is built offline by tools in `bank/`. Nothing in `bank/` is deployed. The output is one SQL file that you paste into Supabase.

| Piece | Where | What it does |
|---|---|---|
| Base problems | `bank/base_problems.yaml` | 20 classic problems across all 13 patterns, written in our own words. Each one names the core idea every variant must keep |
| Candidate variants | `bank/candidates/*.yaml` | 60 pilot variants, 3 per base problem. Nothing here is trusted until it passes verification |
| Schema | `bank/mrbank/schema.py` | Pydantic models for base problems, candidates and verified variants. A bad candidate fails here, before any code runs |
| Generator | `bank/generate_variants.py`, `bank/prompts/*.md` | Asks the LLM for candidates, using two separate calls (a writer and an independent brute-force writer). Not yet run against the real API |
| Sandbox | `bank/mrbank/sandbox.py`, `bank/mrbank/harness.py` | Runs the checks inside a Docker container with no network and tight limits |
| Starter code | `bank/mrbank/codegen.py` | Builds C++, Java, Python and JavaScript starter code from one typed signature, so the languages always agree |
| Verifier | `bank/verify.py` | Runs every candidate through the sandbox. Writes `bank/out/verified/*.json` and `bank/out/verify_report.json` |
| Loader | `bank/load.py` | Turns the verified variants into `bank/out/bank.sql` |
| Schema migration | `supabase/migrations/20261215000001_problem_bank.sql` | Adds the bank columns: `variant_key`, `brute_force`, `signature`, `compare`, `verification`, `source`. Safe to run more than once |
| Tests | `bank/tests/` | The folder exists but has no tests yet |
| CI | `.github/workflows/bank.yml` | Planned. The file is not in the repo yet (see "Still to do") |

### What is real now, and what is not

- **Real:** 60 pilot variants pass the Docker sandbox. `load.py` builds `bank/out/bank.sql`. The migration can run twice.
- **Not yet:** the generator has never been run against the Claude API. There are no unit tests in `bank/tests/`. The CI workflow is not committed. The 60 pilot variants are not in your database until you paste `bank.sql`. Live twists (CLAUDE.md 8.1) come in Phase 4.

## How the pieces connect

```
base_problems.yaml ─┐
                    ▼
candidates/*.yaml ── schema.py (Pydantic) ── verify.py ── sandbox (Docker, no network)
                                                 │             │
                                                 │      harness.py: examples, 300 random cases,
                                                 │      tricky inputs, max-size timing
                                                 ▼
                                    out/verified/*.json  +  out/verify_report.json
                                                 │
                                                 ▼
                                   load.py (+ codegen.py for starter code)
                                                 │
                                                 ▼
                                      out/bank.sql  ── paste into Supabase SQL Editor
                                                 │
                                                 ▼
                    problems + problem_variants (verified = true) ── Phase 2 API picks 2 per interview
```

### Walking through one variant: `two-sum--within-k`

1. **Candidate.** It is in `bank/candidates/two-sum.yaml`. The story: a sensor writes one reading per second. Find two readings taken close together whose sum is the target, with `j - i <= k`. The tie rule says: smallest `j`, then largest `i`. The reference solution keeps the last index of each value in a map. The brute force checks every pair.

2. **Schema check (`schema.py`).** The key must start with the base slug (`two-sum--`). Every example and tricky input must use exactly the parameter names `a`, `target` and `k`. Both solutions must define `close_pair(...)`. There must be exactly 3 hints and 4 follow-ups, and each follow-up needs at least 2 key points.

3. **Static checks (`verify.py`).** The difficulty (easy) must be within one level of the base problem. The hints must not repeat. The statement must differ from the base problem.

4. **Sandbox (`sandbox.py`).** `verify.py` builds a job. The random seed comes from the first 8 hex digits of the SHA-256 of the key, so a re-run uses the same inputs. It starts one container from `python:3.12-slim` with:
   - no network (`--network none`) and a read-only file system
   - 512 MB of memory, 1 CPU, 64 processes at most
   - all Linux capabilities dropped, no privilege escalation
   - user `nobody`, and `harness.py` mounted read-only

5. **Harness checks (`harness.py`).** Inside the container:
   - **Examples.** The reference and the brute force must both return the outputs the author claimed: `[2, 3]` and `[-1, -1]`.
   - **Random cases.** 300 inputs from `gen(rng, "small")` and `gen(rng, "medium")`. Each must pass `valid()`. The reference must equal the brute force on every one.
   - **Tricky inputs.** Six inputs, such as a single element, duplicates, the pair that is exactly `k + 1` apart, and values near 10^9. The harness records the reference's outputs as the expected outputs.
   - **Max size.** Two runs with `n = 10^5`. The reference must finish in under 4 s. This variant took 44 ms.
   - **Types.** Every input and output must match the signature. Ints must fit 32 bits unless the type is `long`.

   The harness prints one JSON line with the result. Any failure becomes a discard.

6. **Stored result.** `verify.py` writes `bank/out/verified/two-sum.json`. Each entry holds the candidate and its verification, including the tricky inputs' expected outputs and the example outputs.

7. **Loader (`load.py`).** For each verified variant it builds one row:
   - `starter_code` comes from `codegen.py` for all four languages.
   - `reference_solution` is the approach text plus the Python reference.
   - `tricky_inputs` get their expected outputs from the sandbox, never from the author.
   - `brute_force`, `signature`, `compare` and `verification` are stored.
   - The row is an upsert keyed by `variant_key`, with `verified = true`.

   The result is `bank/out/bank.sql`. The migration is at the top, so the file is self-contained.

8. **Supabase.** Pasting `bank.sql` and running it adds or updates the `two-sum` problem and the `two-sum--within-k` variant. The browser's column grants do not include `reference_solution`, `tricky_inputs`, `followups`, `hints` or `brute_force`, so the browser never sees them.

9. **The app.** The Phase 2 API picks verified variants for an interview. It avoids ones you have seen. The browser gets the statement, examples, constraints and starter code. Hints come one at a time from the server. Phase 4 will use the stored brute force and tricky inputs to check live twists.

## How to run and test it

### Load the bank into your database (no installs)

1. Open `bank/out/bank.sql` on GitHub, click **Raw**, select all, and copy.
2. In the Supabase dashboard, go to **SQL Editor → New query**, paste, and click **Run**.
3. It should finish without errors. Running it again is safe.
4. Start a Round 1 interview. The picker can now draw from 65 verified variants: the 60 bank variants plus the 5 Phase 2 seed variants.

### Developer commands (from `bank/`)

```bash
cd bank
uv sync
uv run python verify.py                        # needs Docker running; verifies all 60 candidates
uv run python load.py                          # writes out/bank.sql
uv run python load.py --database-url "$DATABASE_URL"   # or run it directly, in one transaction
uv run python generate_variants.py --dry-run   # cost estimate only; no API calls, no key needed
uv run pytest                                  # bank/tests/ is empty, so pytest collects 0 tests
```

Useful options:
- `verify.py --only two-sum` checks one base problem. It writes `out/verify_report.partial.json` instead of the full report.
- `verify.py --unsafe-local` runs without Docker. Use it only for code you wrote yourself. Generated code must always run in the sandbox.
- `generate_variants.py --only two-sum --per-base 3` generates for one base problem. It needs `ANTHROPIC_API_KEY`.
- `generate_variants.py --retry-discarded` makes one repair try for each variant that `verify.py` discarded, with the failure messages in the prompt.

## Numbers

| Measure | Result |
|---|---|
| Base problems | 20, across all 13 patterns |
| Candidate variants | 60 (3 per base), all written in the session (`source: session`) |
| Verified in the final run | 60 of 60 |
| Discarded in the final run | 0 (discard rate 0%) |
| First drafts that failed | 12 of 60 (20%), all fixed by hand |
| Random cases per variant | 300 (80% small, 20% medium), 18,000 in total |
| Examples and tricky inputs | Every variant checked, 5 to 6 tricky inputs each |
| Slowest max-size run | 986 ms (`merge-intervals--strict-overlap`), against a 4 s limit |
| `bank.sql` | 326 KB: 60 variant upserts and 20 problem upserts |
| Verified variants in the app after pasting | 65 (60 bank + 5 seed) |
| API cost | $0 (written in the session, no API key used) |

The 12 first-draft failures were:
- 6 schema errors (a follow-up with only one key point)
- 4 examples or tricky inputs that broke their own constraints (a target of 2 × 10^9 outside the int range, a `k` larger than `n`)
- 1 YAML file that did not parse (an unquoted colon)
- 1 brute force that ran out of memory on a huge interval (exit code 137), rewritten

No reference solution was wrong. These are the same kinds of mistakes an LLM generator makes, which is why the automatic checks matter.

## Scaling to 150 base problems

The target is about 600 variants (150 base problems × 4 variants). Per variant, with `claude-opus-5-5` at $4 in and $20 out per million tokens, the estimate is about $0.25 before discards: about $0.19 for the writer and $0.06 for the brute force. Regeneration adds 10 to 15%.

| Option | Model | Approx. cost for 600 variants | Notes |
|---|---|---|---|
| A. Generate with the API now | `claude-opus-5-5` | $165 to $173 | Simplest. Includes regeneration |
| B. Same, with the Batch API | `claude-opus-5-5` | $83 to $86 | Batch gives 50% off. Not implemented yet |
| C. Cheaper model | `claude-sonnet-5-5` ($2 / $10) | $83 to $86 | About half of option A |
| D. Cheaper model, batched | `claude-sonnet-5-5` | $41 to $43 | Half of option C. Not implemented yet |
| E. Write them in the session | none | $0 API | Like the pilot. Takes several working sessions |

These are estimates, and you decide. Two notes:
- The default cost cap is **$25** (`BANK_MAX_COST_USD`). At Opus prices that stops a run after about 100 variants. Raise the cap to your budget (`--max-cost 200`, or set the environment variable) before a full run.
- Every option still goes through the sandbox. The cost choice only changes who writes the candidates, not how they are checked.

## What breaks at scale, and the fix

- **The paste is too big.** 600 variants make a `bank.sql` of about 3.3 MB (326 KB × 10). The Supabase SQL Editor may struggle. Fix: use `load.py --database-url` directly, or split the file per base problem.
- **Verification is slow.** Each variant runs in its own container. 600 containers take a long time on one laptop. Fix: run `verify.py --jobs 8`, split by `--only`, or run it in CI in parallel jobs.
- **API limits and cost runaway.** A big run can hit rate limits or spend more than planned. Fix: the SDK retries 4 times, each variant gets 2 attempts, and the cost cap stops new work. Run a small batch first and read `out/generation_log.jsonl`.
- **Both writers make the same mistake.** The brute force never sees the reference, which catches most misreadings. It cannot catch a misreading that both writers share. Fix: the examples are checked against both solutions, and a human reviews a sample of each batch.
- **300 random cases can miss a rare bug.** A bug that appears on only one input in 10,000 can pass. Fix: the tricky inputs and the max-size run help. Phase 8 adds real execution in a second sandbox (CLAUDE.md 8.5).
- **Two runs write the same file.** `save()` reads and then writes one base file. Two generator runs on the same base problem at once can lose writes. Fix: run one generator at a time, or use a lock.
- **The app loads every variant into memory.** This is fine at about 600 variants. At around 10,000, the picker should choose in SQL.

## Still to do

- Add the CI workflow `.github/workflows/bank.yml` (not committed yet). It should:
  - run `verify.py` in Docker on every pull request that changes `bank/`
  - provide a manual **Run workflow** button that runs `generate_variants.py` with the `ANTHROPIC_API_KEY` repository secret, then `verify.py`, then `load.py`, and uploads `bank.sql` as a downloadable artifact
- Add unit tests in `bank/tests/` for the schema, `codegen.py` and `load.py`, with the LLM mocked.
- Decide the cost option (A to E above). Then run the generator on a small batch, and review 5 variants side by side with their base problems.

## Five interview questions about this phase

**1. Why does the bank use two separate LLM calls, and why must the brute-force writer not see the reference?**
The writer writes the statement, the reference and the tests. If one model writes everything, it can misread the problem and make the reference and its own examples agree with each other. A second call that only sees the statement, constraints, signature and example inputs writes an independent brute force. If the two disagree, `verify.py` catches it. The brute force must not see the reference, or it would copy the same mistake. The trade-off is one extra call per variant, about 20% of the cost.

**2. The tricky inputs have expected outputs. Why are they computed by the reference and not written by the model?**
A model asked to write an expected output for a tricky input can make an arithmetic slip and write it with confidence. Computing the output from the reference, and checking it against the brute force, removes that risk. The only expected output the model writes is the one for the examples in the statement, and those must match both solutions, or the variant is discarded.

**3. What does the Docker sandbox protect against, and what does it not?**
It protects the machine running the pipeline. The code is generated, so it is untrusted. The container has no network, so it cannot send data out. It is read-only, has 512 MB of memory, 1 CPU, 64 processes and no capabilities, and runs as `nobody`. Each variant gets a fresh container. It does not protect against wrong answers. A solution can run safely and still be wrong; that is what the checks against the brute force are for. The timeouts also do not stop a slow but correct solution from passing on small inputs; the max-size run covers that.

**4. Why upsert by `variant_key` and switch off missing variants, instead of deleting them?**
Past interviews point at variant ids. Deleting a variant would break those rows or their foreign keys, and history would be lost. An upsert keeps the same row when a variant is regenerated, so re-running `bank.sql` is safe. A variant that no longer passes verification is set to `verified = false`, so it is no longer served but its history stays. The seed variants have no `variant_key`, so the loader never touches them.

**5. The generator can run for hours and cost real money. How do you keep a bad run from costing too much?**
Four guards. The cost is counted from the token usage of every call and logged to `out/generation_log.jsonl`. The run stops starting new variants once it passes `--max-cost`, which defaults to $25 from `BANK_MAX_COST_USD`. Each call uses structured outputs, so the reply is valid JSON for the Pydantic model. Schema errors count as one failed attempt, not a crash. The model's server-side fallback handles refusals inside the same call. The trade-off: a $25 cap is too small for a full 600-variant Opus run, so the cap must be raised on purpose.
