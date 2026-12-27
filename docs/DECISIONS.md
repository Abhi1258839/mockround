# Decisions

Every technical choice: what we chose, why, what else we considered, and the trade-offs.
Newest entries at the bottom of each phase.

## Phase 1 — Frontend with fake data (14 Dec 2026)

### Next.js 16 (App Router) + TypeScript (strict) + Tailwind CSS 4
- **Why:** Chosen in CLAUDE.md section 2. App Router gives nested layouts, which we use for the top bar (`app/(main)/layout.tsx`) and for the interview session (`app/interview/[sessionId]/layout.tsx`). Deploys on Vercel without config.
- **Alternatives:** Vite + React Router (lighter, but we'd hand-roll routing, layouts and deployment); Remix.
- **Trade-offs:** Next.js 16 turns on Cache Components by default, so any route that reads request-time data (our `[sessionId]` param) must read it inside `<Suspense>`. We do that in the interview layout.

### Design tokens in Tailwind's `@theme`
- **Why:** The colours, radius and fonts from section 3 live in one place (`app/globals.css`) and become utility classes (`bg-accent`, `text-muted`, `rounded-[var(--radius-card)]`).
- **Alternatives:** A separate tokens file plus CSS variables only; a component library such as shadcn/ui.
- **Trade-offs:** No component library means more hand-written components, but the UI matches the spec exactly and adds no dependency.

### Fonts with `next/font/google` (Space Grotesk, Inter, JetBrains Mono)
- **Why:** Self-hosted at build time, no layout shift, no request to Google from the user's browser.
- **Trade-off:** The build machine needs internet access to download the fonts once.

### Monaco via `@monaco-editor/react`, bundled from the `monaco-editor` package (not the CDN)
- **Why:** Same editor as VS Code (section 2). By default the React wrapper downloads Monaco from cdn.jsdelivr.net at runtime; some college and office networks block that CDN, and it fails offline. We pass the bundled package to the wrapper with `loader.config({ monaco })` and start Monaco's web worker with `new Worker(new URL("monaco-editor/editor/editor.worker.js", import.meta.url))`, which the bundler understands.
- **Alternatives:** Keep the CDN (smaller bundle, nothing to configure); CodeMirror 6 (much lighter, about 10 times smaller, but less like VS Code and weaker C++/Java highlighting out of the box).
- **Trade-offs:** Monaco is large (a few MB). It is loaded only on the coding screen, with `next/dynamic` and `ssr: false`, so other screens don't pay for it. Only the base editor worker is set up; language workers (TypeScript, JSON) aren't needed because we never run or type-check the student's code.

### Interview state in React context, saved to `sessionStorage`
- **Why:** Phase 1 has no backend. One `SessionProvider` holds the whole interview state (`lib/interview/session.ts`). Every update is written to `sessionStorage`, so a page refresh doesn't lose the interview. The shape mirrors what Phase 4 will keep in Redis.
- **Alternatives:** Zustand or Redux (another dependency for little gain at this size); `localStorage` (would leak old interviews across tabs and days); the URL (too much state).
- **Trade-offs:** State is per browser tab. Opening the interview link in a new tab shows "Interview not found". Acceptable for fake data; Phase 4 moves the source of truth to the server.

### Timers stored as round start times, not as counters
- **Why:** We save `roundStartedAt[round]` and compute time left as `duration − (now − start)`. A refresh, a sleeping laptop or a slow tab can't add time. It is also how the server will enforce timers in Phase 4 (section 11: "the server enforces timers").
- **Trade-off:** In Phase 1 the clock is the browser's, so a student could change it. Phase 4 moves this to the server.

### Scoring rules as pure functions with unit tests
- **Why:** Hint penalties, the cutoff rule (average ≥ cutoff **and** one fully correct problem), round weights (50/30/20, renormalised over rounds taken) are real business rules even though the judge is fake. They live in `lib/interview/scoring.ts` and are tested, so Phase 4 can move them to the API with the same tests.
- **Fake parts (clearly marked in code):** the judge's review is fixed mock JSON per problem; the explanation score is 5 for the approach + 5 per follow-up answered; Round 2 treats an answer of 8+ words as "good"; Round 3's score grows with the number of ladder steps answered.

### Scripted, streamed interviewer replies
- **Why:** `useScriptedReply` reveals the reply a few characters at a time after a short pause, the way `ai_text_delta` events will arrive over the WebSocket in Phase 4. The panels already handle a partly streamed message, a disabled input while the AI is "speaking", and the voice/text toggle.
- **Trade-off:** Replies are fixed scripts, so they don't react to what the student wrote (except the length checks above).

### Vitest for unit tests
- **Why:** Section 16 asks for tests alongside features. Vitest runs TypeScript directly, understands the `@/` path alias, and is a dev-only dependency (nothing ships to users).
- **Alternatives:** Jest (needs more TypeScript/ESM setup); Node's built-in test runner (no alias support).
- **Note:** Vitest 5 needed `@types/node` 22 or newer, so we moved from the template's `@types/node@20` to 22.

### Rounds the student unticks are skipped
- **Why:** Setup lets the student untick rounds (section 3.2). `lib/interview/flow.ts` always orders rounds coding → fundamentals → resume and skips the unticked ones; the scorecard shows "Not taken" and renormalises the overall score.

### Round 1 not cleared still lets you continue, in practice mode
- **Why:** Section 3.4 says rounds 2–3 can still be taken in practice mode, marked as such. We set `practiceMode` on the session and show a "Practice mode" badge on later rounds and on the scorecard.

### Experiences page included as a placeholder
- **Why:** The top bar links to it on every screen. It shows sample cards; the real feature is Phase 7.

## Phase 2 — Backend, database, login, deploy (14 Dec 2026)

### Render (free plan) for the API, chosen by you
- **Why:** $0 while building, deploys from `render.yaml` in the repo, health checks and auto-deploy on push. Singapore region is closest to India.
- **Alternatives:** Railway Hobby (~$5/month, no sleeping), Render Starter (~$7/month, no sleeping).
- **Trade-offs:** free instances sleep after 15 minutes idle; the first request then takes about a minute. The frontend shows "It may be waking up". Moving to a paid plan is one setting.

### Render's native Python runtime with `uv`, not a Dockerfile
- **Why:** nothing to build or debug locally, and `uv sync --frozen` installs exactly the versions in `uv.lock`.
- **Alternatives:** a Dockerfile (portable to Railway, Fly, Cloud Run).
- **Trade-offs:** tied to Render's build image. We'll add a Dockerfile when the worker arrives (Phase 4/7) or if we move hosts.

### asyncpg directly, no ORM
- **Why:** the queries are simple and explicit, fast, and we need per-transaction control (`set local role authenticated` and JWT claims so RLS applies to the API's own reads).
- **Alternatives:** SQLAlchemy 2 (async) or SQLModel; supabase-py over PostgREST.
- **Trade-offs:** hand-written SQL and no migrations tool in Python. Migrations live in `supabase/migrations` as plain SQL, which Supabase understands natively. `statement_cache_size=0` keeps it compatible with Supabase's pooler.

### The API reads as the user, writes as the server
- **Why:** reads of a user's data run as the `authenticated` role with their id, so RLS protects us from our own bugs. Writes of scored data use the API's privileged connection, because the browser must never be able to write scores (see RLS below).
- **Trade-off:** two kinds of transaction to keep straight; `db.as_user()` vs `db.service()` makes it explicit.

### RLS: browser can read its own data, never write scores; column grants hide server-only fields
- **Why:** the publishable key is public, so RLS is the real security boundary. Sessions, rounds, submissions, scorecards and topic scores are select-only (plus delete for your own sessions and resumes). `problem_variants` exposes only safe columns; the reference solution, tricky inputs, follow-up key points and hints are hidden. Experiences can be inserted only as your own and never pre-approved.
- **Alternatives:** RLS rows only, plus a view for safe columns.
- **Trade-offs:** column grants mean `select *` fails for the browser on `problem_variants`; it must name columns. Tests check every rule.

### JWT verification with Supabase's JWKS (ES256/RS256), HS256 only as a fallback
- **Why:** new Supabase projects sign tokens with asymmetric keys. The API verifies with the public key (cached 10 minutes, like Supabase's edge cache), checking signature, expiry, audience `authenticated` and issuer. HS256 with `SUPABASE_JWT_SECRET` works for older projects and for tests.
- **Alternatives:** call `GET /auth/v1/user` on every request (always current, but a network call each time).
- **Trade-offs:** a token stays valid until it expires even after sign-out.

### Next.js `proxy.ts` + `@supabase/ssr` for login
- **Why:** Next.js 16 renamed middleware to proxy. The proxy refreshes the session cookie and redirects signed-out visitors to `/login`, using `getClaims()` (verifies the token) rather than `getSession()` (only reads the cookie). Google OAuth returns to `/auth/callback`, which exchanges the code for a session.
- **New dependencies:** `@supabase/supabase-js`, `@supabase/ssr` (both part of the chosen Supabase Auth stack).
- **Env name:** Supabase now calls the public key the "publishable key", so we read `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` and fall back to `NEXT_PUBLIC_SUPABASE_ANON_KEY` (the name in CLAUDE.md section 15).

### Pages fetch from the browser, not in Server Components
- **Why:** the API is on another host and authenticates with a Bearer token the browser already has. Client fetching keeps one code path, works with Cache Components without extra Suspense boundaries, and shows clear loading and "server waking up" states.
- **Alternatives:** Server Components calling the API with the token from the cookie (faster first paint, no loading flash).
- **Trade-offs:** a brief "Loading…" on each screen. Worth revisiting in Phase 9 for Home.

### Server is the source of truth for anything scored; the chat stays in the browser for now
- **Why:** problems, hints, submissions, round results, the cutoff and the scorecard are on the server, so refreshing or opening the interview in another tab can't change a score. The scripted conversation is kept in `sessionStorage` until Phase 4 moves turns to the server over the WebSocket.
- **Trade-off:** Phase 2 lets the browser report how many follow-ups were answered, the depth reached per fundamentals topic and the number of resume answers (the judges for those arrive in Phases 4 and 5). The server does all the arithmetic and enforces ranges, but a determined student could inflate those inputs until then.

### Interview state in Postgres for Phase 2 (`interview_sessions.current_round`, `rounds.details`)
- **Why:** only request/response endpoints so far, so Postgres is enough and avoids running Redis yet. State-changing endpoints lock the session row (`select … for update`) so double clicks can't double-submit.
- **Phase 4:** live state moves to Redis as CLAUDE.md section 4 says.

### Small schema additions beyond section 6
- `problem_variants.starter_code` (per-language function signatures for the editor), `resumes.file_name`, `interview_sessions.rounds_selected` and `current_round`, `rounds` unique per (session, kind), `code_submissions.problem_index` and `explanation`, and `not null` on foreign keys that must exist. All in the first migration with comments.

### Placeholder judge until Phase 4
- **Why:** lets every screen and the scoring arithmetic work end to end with the real JSON shape. It gives a fixed review (25/35, 15/20, 6/10, 7/10, `confidence: low`, `placeholder: true`) if there are at least 3 meaningful lines of code beyond the starter, and 0 otherwise. The UI labels it clearly.

### Round 2 score weighted by the role's subject weights
- **Why:** CLAUDE.md section 9 says so; Phase 1 used a plain mean. Weights are renormalised over the subjects actually covered.

### Seed variants are generated and verified, not typed
- **Why:** `supabase/seed_src/build_seed.py` runs each reference solution against a brute force on 300 random inputs and computes the tricky inputs' expected outputs, so no expected output is hand-typed. It's a small preview of the Phase 3 pipeline (no Docker sandbox yet, because it runs only our own code).
- **Demo history** is a function (`seed_demo_history(user_id)`), because a real user id exists only after sign-in.

### Content files: one topic per subject for now
- `content/roles.yaml` and `content/topics/*.yaml` hold the Phase 1 topics with key points added. Key points are server-only. Phase 5 grows this to 10–20 topics per subject for your review.

### No Celery/Redis yet
- **Why:** nothing slow runs in Phase 2. Resume upload stores the PDF; parsing is a worker job in Phase 5. The scorecard is computed synchronously when the interview ends (small arithmetic); Phase 7 moves it to the worker when it calls the LLM.

### Daily limit enforced now
- `DAILY_INTERVIEW_LIMIT` (default 3) is checked when creating a session (HTTP 429). It was cheap to add and protects the free tiers.

## Design change for Phase 5 (14 Dec 2026)

### Round 2 questions: hybrid of fixed topics and AI-written questions (chosen by you)
- **Decision:** topic lists per role and subject stay fixed in `content/`. Each interview picks topics at random (weighted by subject weight, leaning towards the student's weak topics, avoiding recently asked ones). The interviewer LLM writes a fresh question at each depth level rather than reading a fixed one. Each level keeps fixed **key points** for the judge. Real questions from approved Experiences posts are added to a topic's pool over time and can be used as seeds or asked word for word.
- **Why:** fixed question lists get memorised and shared, which defeats the point (the same reason Round 1 uses twisted variants). Fully random questions from the internet would make scores impossible to compare across attempts and students, and copying from websites raises quality and copyright problems. Fixed key points keep the judging consistent while the wording changes.
- **Alternatives:** fixed questions only (consistent, but memorisable); fully AI-chosen topics and questions (fresh, but inconsistent scoring and drift outside the syllabus); scraping questions from the internet (copyright and quality risk, CLAUDE.md 8.1 says to write in our own words).
- **Trade-offs:** one more LLM call per question (cost and about 1 s of latency, which can be hidden by generating the next question while the student answers). Generated questions must be checked against the level's key points, so a question can't ask about something the key points don't cover; the judge prompt treats the key points as the rubric, not the generated wording.

## Design change for Phases 3, 4 and 8 (14 Dec 2026)

### Round 1 problems: live AI twists on top of the verified bank (chosen by you)
- **Decision:** the offline verified bank (Phase 3) stays as the base. In each interview the AI makes a live twist of a verified variant (new story, constraint or rule, same pattern and difficulty) and, in the same step, writes its own reference solution and 5–6 tricky tests. A separate checker call dry-runs those tests against the original variant's verified solution (adapted to the new rule where the rule changed). The twist is shown only if every test agrees; otherwise the student gets the verified variant. The twist and its tests are stored so the judge and evals use exactly what the student saw. Details in CLAUDE.md 8.1 and 8.2.
- **Why:** a fixed bank of ~500 variants can still be memorised and shared within a batch. Live twists make every interview fresh, and the check plus fallback means no student ever gets a broken problem.
- **Alternatives:** bank only (safe, but memorisable over time); fully AI-generated problems with no bank (fresh, but nothing verified to check against or fall back to, and difficulty drifts); running the twist in a sandbox from day one (strongest check, but needs secure execution infrastructure before Round 1 even works).
- **Trade-offs:** two extra strong-model calls per problem (cost, roughly 5–10 s, hidden by generating while the student reads the intro). An LLM dry-run can miss bugs a real run would catch, so some wrong twists may pass and some good ones get rejected; we log the twist pass rate and the fallback rate, and Phase 8 replaces the dry-run gate with real execution.

### A sharper Round 1 judge (chosen by you)
- **Decision:** the judge first summarises the student's approach and maps it to the reference, then dry-runs the code on every example and tricky input, invents 2–3 extra edge cases aimed at the code's own weak spots, checks complexity, and for unfinished or wrong code judges whether the direction would work. Disagreement between traces or low confidence triggers one independent re-run, and if they still differ the review says the interviewer isn't sure instead of giving a confident wrong verdict. Details in CLAUDE.md 8.3.
- **Why:** with no code execution in the app until Phase 8, the judge is the only thing deciding correctness, and wrong grades destroy trust fastest.
- **Alternatives:** single-pass trace on the tricky inputs only (cheaper, misses bugs outside the fixed tests); execution-only grading (accurate on outputs but says nothing about approach, direction or explanation).
- **Trade-offs:** longer prompts and sometimes a second judge run: more cost and latency, still within the 20 s p95 target from section 13. Accuracy is measured against real execution in the Phase 8 eval (section 12).

### Code-execution sandbox as a second check in Phase 8 (chosen by you)
- **Decision:** Phase 8 adds an isolated sandbox (no network, resource limits, throwaway container per run) that runs each twist's reference on its tests before serving it, and runs the student's code on the tests. Execution wins on correctness when it disagrees with the judge; the judge still writes the review. This relaxes the earlier rule that the app never executes code. Details in CLAUDE.md 8.5.
- **Why:** real execution is the ground truth for outputs; using it as a second check catches what an LLM trace misses, without making the product depend on it from day one.
- **Alternatives:** keep the app execution-free forever (simpler and safer, but accuracy capped by the LLM); a hosted execution API (less to run ourselves, but a new paid service and student code leaving our system).
- **Trade-offs:** running untrusted code is the biggest security surface in the app, so it needs strict isolation, limits and monitoring, plus extra hosting cost. Which sandbox to use is a Phase 8 choice to be offered as options then.

## Phase 3 — Problem bank (14 Dec 2026)

### Verify every candidate in a Docker sandbox with fixed limits
- **Decision:** `verify.py` runs each candidate in its own throwaway container from `python:3.12-slim`, with `--network none`, a read-only file system, 512 MB memory, 1 CPU, 64 processes, all capabilities dropped, no privilege escalation, user `nobody`, and a wall-clock timeout. The harness file is mounted read-only.
- **Why:** The code is written by an LLM, so it is untrusted. The sandbox protects the machine that runs the pipeline and stops generated code from reaching the network or the disk. One container per variant means one bad variant cannot affect another.
- **Alternatives:** Run the checks in a plain subprocess (fast and simple, but unsafe for generated code); use a managed code-execution service (no Docker needed, but a paid service and our generated code leaves our machines); use a VM per run (stronger isolation, much slower).
- **Trade-offs:** Docker must be running, and the first run pulls the image. Each container starts fresh, so a 600-variant run is slower than in-process checks. A `--unsafe-local` flag exists for our own tests only.

### A second, independent call writes the brute force
- **Decision:** The writer (strong model) writes the statement, reference, tests and follow-ups. A second call that sees only the statement, constraints, signature and example inputs writes the brute force. It never sees the reference.
- **Why:** If one model writes both solutions, a misreading of the statement can make them agree with each other and pass. An independent writer that starts from the statement only catches misreadings, because the two solutions differ when the statement is read differently.
- **Alternatives:** One call that writes everything (cheaper, one point of failure); a human writes the brute force (best quality, does not scale); a third call that reviews the first two (more cost, and it can share the same reading).
- **Trade-offs:** About 20% of the cost per variant. Two writers can still share a misreading, which the examples and human sampling are meant to catch.

### Expected outputs are computed, not typed
- **Decision:** Expected outputs for tricky inputs are computed by the verified reference solution in the sandbox and stored. Example outputs claimed by the author must match both the reference and the brute force, or the variant is discarded.
- **Why:** A model that types an expected output can make an arithmetic mistake and state it with confidence. Computing the output removes that risk, and the only typed values left are the examples, which are checked against two solutions.
- **Alternatives:** Trust the author's expected outputs (simplest, unsafe); compute them only once and never check the examples (cheaper, misses wrong examples).
- **Trade-offs:** If both solutions are wrong in the same way, the expected output is wrong too. Phase 8's real execution and human checks are the second line of defence.

### Typed signature, starter code generated from it
- **Decision:** Each variant has a typed signature (`name`, `params` with types, `returns`) using a fixed set of types: `int`, `long`, `double`, `bool`, `string`, `char`, arrays up to 2D, `ListNode` and `TreeNode`. `codegen.py` builds the C++, Java, Python and JavaScript starter code from it. Ints must fit 32 bits unless typed `long`, and the harness checks this.
- **Why:** Starter code written by the LLM could disagree across languages or with the tests. Generating it from the signature means all four languages match the tests. Types also let the harness check inputs and outputs.
- **Alternatives:** Ask the LLM for each language (more tokens, can drift); a single language only (simpler, but the app offers four); no types (simplest, but the harness cannot check overflow or convert linked lists and trees).
- **Trade-offs:** A small fixed type set, so some problems cannot be expressed yet. Adding a type means changing `schema.py`, `codegen.py` and the harness together.

### Input generator and validator per variant, with three sizes
- **Decision:** Each variant includes `gen(rng, size)` and `valid(...)`. `gen` makes inputs for three sizes: `small` (n up to about 8, many duplicates and edge cases), `medium` (n up to about 30, slow brute force still works) and `max` (the largest input the constraints allow). `valid` checks every constraint. Random cases that fail `valid` are not used.
- **Why:** Random tests need inputs that follow the constraints, or they test the wrong problem. Three sizes cover correctness (small), a wider range against the brute force (medium) and speed (max).
- **Alternatives:** One generic random generator for all problems (cheaper to write, but cannot follow each problem's constraints); a hand-written list of inputs only (fixed, misses cases).
- **Trade-offs:** Two more pieces of generated code per variant, which can have bugs too. The harness treats a generator that fails as a failed variant.

### Candidates in YAML or JSON, validated by a Pydantic schema
- **Decision:** Candidates are `candidates/*.yaml` or `*.json`, both loaded by one loader. The pilot is written in YAML so it is easy to read. The generator writes JSON. Every candidate is validated by `VariantCandidate` (Pydantic, strict, extra fields forbidden) before any code runs.
- **Why:** YAML is easy to read and review by hand. JSON is what the model returns with structured outputs. A strict schema stops a missing or extra field from reaching the database.
- **Alternatives:** YAML only (readable, but needs more care with quoting); one database table per candidate (queryable, but harder to review in a pull request); no schema (fastest, but errors show up late).
- **Trade-offs:** Two formats to support. The loader reads both, so a file can be moved between them.

### Schema errors count as discards, the run keeps going
- **Decision:** A candidate that fails the schema or cannot be parsed is recorded as discarded, with the error, in `verify_report.json`. The other candidates still run.
- **Why:** One bad candidate out of 600 should not stop the run. Counting it as a discard keeps the discard rate honest and gives the repair step (`--retry-discarded`) the error message.
- **Alternatives:** Stop on the first error (strict, but one bad file blocks everything); skip the bad candidate silently (hides problems).
- **Trade-offs:** A broken file can look like a small discard rate. The report shows every failure, so this is visible.

### Upsert by `variant_key`, and switch off missing variants instead of deleting
- **Decision:** `load.py` upserts each problem by `slug` and each variant by `variant_key` (`<base-slug>--<twist-slug>`). A bank variant that is no longer verified is set to `verified = false`. Nothing is deleted. The Phase 2 seed variants have no `variant_key`, so they are not touched.
- **Why:** Re-running the load must be safe. Past interviews reference variant ids, so deleting a variant would break history. A stable key means a regenerated variant updates the same row.
- **Alternatives:** Delete and reinsert everything each time (simple, but breaks references and history); use the database id as the key (unstable across environments).
- **Trade-offs:** Retired variants stay in the table forever. They are small and not served, so this is acceptable.

### One `bank.sql` to paste into Supabase
- **Decision:** `load.py` writes one `bank.sql` file. It starts with the migration, then the problem and variant upserts, all in one transaction. You paste it into the Supabase SQL Editor. `load.py --database-url` can also run it directly.
- **Why:** Pasting into the SQL Editor needs no installs, no keys on your laptop and no command line. A single file is also easy to review in a pull request and to download from CI.
- **Alternatives:** Run a migration tool such as Supabase CLI (more correct for a team, but more setup for one person); a script that calls the Supabase API (needs keys locally).
- **Trade-offs:** At 600 variants the file is about 3.3 MB, which the SQL Editor may find slow. The direct `--database-url` path or splitting per base problem is the fix.

### GitHub Actions for CI checks and paid generation, with a repository secret
- **Decision:** On every pull request that touches `bank/`, GitHub Actions re-runs `verify.py` in Docker. A manual **Run workflow** button runs `generate_variants.py` with the `ANTHROPIC_API_KEY` repository secret, then `verify.py`, then `load.py`, and uploads `bank.sql` as a downloadable artifact. The workflow file is planned and is not committed yet.
- **Why:** CI checks every pull request with the same sandbox, so nobody has to trust a local run. Generation costs money, so it runs only when a person presses the button. The API key stays in the repository secret, never in code.
- **Alternatives:** Run everything on a laptop (free, but no shared record and Docker is needed locally); a scheduled generation job (no human check on spending).
- **Trade-offs:** CI minutes and the secret must be set up once. The repository secret can be read by anyone who can run the workflow, so only trusted people should have that access.

### Structured outputs, a server-side fallback, and a $25 default cost cap
- **Decision:** The generator asks for structured outputs that match the Pydantic models, and uses the server-side fallback for refusals. Every call's tokens and cost go to `out/generation_log.jsonl`. New variants stop once spending reaches `--max-cost`, which defaults to `BANK_MAX_COST_USD` or **$25**. A failed attempt is retried once.
- **Why:** Structured output means the reply is valid JSON for the models, so the code does not parse free text. The fallback handles a refusal inside the same call instead of failing the variant. The cap protects against a run that costs more than planned.
- **Alternatives:** Parse free text with regular expressions (fragile); no cap (simplest, risky); a hard cap of $0 by default (safe, but needs a second step for every run).
- **Trade-offs:** $25 covers only about 100 Opus variants, so a full 150-base run needs the cap raised on purpose. The fallback may use a different model for a refused call, which should be noted in the log.

### Pilot of 60 variants written in the session at $0
- **Decision:** The first 60 variants (20 base problems, 3 each) were written by Claude in the working session, in the format the generator writes. They are marked `source: session`. No API key was used. `generate_variants.py` has not been run against the API yet.
- **Why:** It proved the whole pipeline end to end at no cost. It showed the automatic checks catch real mistakes (12 of 60 first drafts failed and were fixed) before we pay for generation at scale.
- **Alternatives:** Run the generator on the pilot straight away (tests the real API path, costs about $15 for 60 variants); write fewer variants (faster, but a weaker test of the checks).
- **Trade-offs:** Writing in the session takes several working sessions for 600 variants and is not a repeatable process. The generator must still be run against the API before the full run, so its path is tested for real.

## Phase 4 — Round 1 live (15 Dec 2026)

### Google Gemini API on the free tier instead of Anthropic
- **Decision:** The app's LLM is Google Gemini, called over its REST API with `httpx` (no new SDK). Interviewer chat uses `LLM_MODEL_FAST` (default `gemini-3.5-flash-lite`); twists, the twist checker, the judge and explanation grading use `LLM_MODEL_STRONG` (default `gemini-3.8-flash`). The wrapper in `api/app/ai/llm.py` is provider-neutral (`LLM.json(system, user, schema, tier)`), so another provider is one new class.
- **Why:** The owner does not want to pay for LLM calls. As of Dec 2026 Gemini's free tier covers the 3.x Flash and Flash-Lite models; Google no longer publishes fixed free-tier numbers (they show per project at aistudio.google.com/rate-limit; third-party trackers report roughly 10 requests/minute and ~1,500/day for Flash). Model names are env vars because Google renames and retires models often.
- **Alternatives:** Anthropic Claude (stronger judge, but paid only); OpenAI (paid); a local open model (free, but no GPU on Render's free plan).
- **Trade-offs:** Free-tier data may be used by Google to improve its products, so the app must not send personal data beyond what the interview needs (code and answers; no names or resume text in Round 1). Flash is a weaker judge than a top paid model; Phase 8's sandbox and judge-accuracy eval are how we'll know how much. Daily quota resets at midnight Pacific (1:30 PM IST).

### Designed for free-tier rate limits
- **Decision:** At most 3 concurrent LLM calls per server; retries with backoff that honour Gemini's `retryDelay` on 429/5xx (4 attempts); a daily-quota 429 fails fast with a clear message; one repair attempt for invalid JSON. Calls per interview problem: 2 for the twist, 1 judge (2 only when unsure), 1 grade, plus 1 per student chat message (capped at 30 per problem). The interviewer asks the next follow-up from the judge's list without an extra call.
- **Why:** About 25–35 calls per full Round 1 keeps a free project usable for dozens of interviews a day.
- **Trade-offs:** No proactive interviewer comments from code snapshots (each would cost a call); the code is sent with each student message instead.

### Interview state stays in Postgres, no Redis
- **Decision:** Round 1 state (current problem, stage, follow-up index, twist status) stays in `rounds.details`; the transcript goes to `turns`; twists go to a new server-only table `problem_twists`.
- **Why:** Render's free plan has no free Redis, request rates are a few per minute per student, and Postgres already survives restarts. Any API instance can serve any session because nothing lives in memory except the background twist task, and a twist that misses its deadline (e.g. after a restart) falls back to the verified variant when the session is next read.
- **Alternatives:** Redis (CLAUDE.md's plan; faster, but another service to run and pay for at scale).
- **Trade-offs:** Phase 8 load tests will show whether Postgres row locks become a bottleneck at 200 concurrent interviews; Redis is the fix then.

### Plain REST turns instead of a streaming WebSocket (for now)
- **Decision:** `POST /sessions/{id}/chat` sends one student message (with the current code) and returns the interviewer's reply. No token streaming.
- **Why:** Lean and robust: works through Render's free plan and any proxy, simple to test. Replies are 1–2 sentences, so streaming saves little, and free-tier latency is dominated by the model, not the transport.
- **Alternatives:** The WebSocket from CLAUDE.md section 7 (needed for voice in Phase 6).
- **Trade-offs:** First-token latency target (< 1.5 s) isn't met in text mode on free Flash-Lite; the WebSocket arrives with voice in Phase 6.

### Live twists: background generation, independent checker, verified fallback
- **Decision:** On session creation a background task twists problem 1, then problem 2 (writer call, then a checker that sees only the inputs and derives outputs from the verified original). Served only if every output matches and the checker's confidence is high; otherwise, on any error, or after `TWIST_BUDGET_SECONDS` (default 60 s per problem, longer than CLAUDE.md's 8 s because free-tier calls are slow), the verified variant is served. The twist keeps the original function signature so the starter code still fits. The round timer starts when problem 1 appears.
- **Trade-offs:** The student may wait up to a minute before problem 1. Twist pass rate and time are logged (`twist session=... passed=... ms=...`) and stored in `problem_twists`.

### Judge: one strong call, a second only when unsure
- **Decision:** The judge prompt (`judge_code.v1.md`) requires understand → trace every example and test → hunt 2–3 extra edge cases → direction check → complexity → quality, and returns JSON validated by Pydantic. Scores are clamped to the rubric maxima, and `fully_correct` is forced false if any trace mismatches. A second run happens when confidence is low or the output contradicts itself; if the two runs disagree on `fully_correct` or by more than 10 points, scores are averaged, `fully_correct` needs both runs, and the review is shown as low-confidence.
- **Trade-offs:** Without execution the judge can still be wrong; Phase 8 adds the sandbox and measures it.

### Fix (15 Dec 2026): follow-ups judged per answer, built from the student's code
- **Problem:** The screen added 5 points per follow-up answer on its own (a Phase 1 estimate), so points appeared without any judging. Follow-up questions could drift into generic bank questions, and after one probe an answer was accepted with "Okay." unjudged.
- **Decision:** The judge prompt (`judge_code.v2`) now writes exactly 4 questions tied to the student's code (their bug or trickiest input, complexity of *their* code, an edge case they miss, a design choice), quoting their lines or variables, and grades the approach explanation (0–7). Every follow-up answer goes to a strong-model assessor (`followup_assessor.v1`) with the student's code, the judge's findings and the reference solution; it scores 0–10 and decides probe or move on. Explanation = approach (0–7) + each question's judged score scaled to 18/number of questions; unanswered questions earn 0. The screen shows only the server's numbers and each answer's verdict.
- **Trade-offs:** One strong-model call per follow-up answer instead of a fast one, plus no separate grading call at the end: about the same total calls on the free tier, slower per reply (a few seconds).

## Phase 5 — Rounds 2 and 3 (15 Dec 2026)

### Topic content: 10 topics per SDE-intern subject, written once, reviewed by the owner
- **Decision:** `content/topics/{dsa,oop,dbms,os,cn}.yaml` each have 10 topics × 4 depth levels (definition → why/how → trade-offs → tricky scenario), with a question, a nudge and 2–3 key points per level, in our own words. Other roles' subjects (system design, statistics, ML, digital electronics, C) keep their one-topic seed for now.
- **Why:** Fixed key points keep scores comparable across interviews; 10 topics is enough variety for the first users. Adding topics is a YAML edit.
- **Trade-offs:** Needs human review for accuracy before many students rely on it.

### Round 2: server-driven ladder, fresh questions per topic, judge per answer
- **Decision:** At session creation the server picks one topic per subject (heavier subjects first; weak topics up to 3x as likely; topics from the last 3 interviews 10x less likely). When a topic starts, one fast-model call rewrites all 4 ladder questions and nudges (`interviewer_fundamentals.v1`); if it fails, the YAML questions are used. Every answer is scored 0–10 by a separate strong-model judge (`judge_fundamentals.v1`) against that level's key points. Score ≥ 6 → one level deeper; below 6 → one nudge (the second answer is capped at 7), then move on; ~3 min per topic. Topic score = level scores weighted 1 / 1.5 / 2 / 2.5 (deeper counts more), 0–100; round = topic scores weighted by the role's subject weights; `topic_scores` keeps a running average.
- **Why:** Rewriting the 4 questions in one call (not one call per question) keeps it to ~5 fast calls + ~12–15 strong calls per round on the free tier. Interviewer and judge stay separate (CLAUDE.md 4).
- **Alternatives:** One call per turn that both judges and asks (cheaper, but the judge would be inflated by the conversation); per-question rewording (more calls).
- **Trade-offs:** The next question doesn't react to the exact wording of the previous answer; the nudge is written up front.

### One `POST /sessions/{id}/talk` endpoint for Rounds 2 and 3
- **Decision:** `{action: start | answer | skip | end, text}`; the server owns all state (`rounds.details`), writes both sides of the transcript to `turns`, and returns the whole session view. The browser no longer reports results; Phase 2's `fundamentals`/`resumeAnswered` fields in `/next` are kept only for interviews created before Phase 5.
- **Why:** Same lean REST pattern as Round 1 (see Phase 4); refresh-safe; nothing scored in the browser.

### Resume parsing: pypdf + one Gemini call, then a correction screen
- **Decision:** On upload, a background task extracts text with `pypdf` (first 6 pages) and one strong-model call (`resume_parser.v1`) returns projects (name, summary, stack, type, what the student owned, claims), skills and experience. Emails, phone numbers and links are scrubbed. The student checks and edits it on `/resume`; Round 3 uses the corrected version. Scanned PDFs or failures show a clear message and an empty form to fill in by hand.
- **Why:** `pypdf` is small and pure Python (new dependency, recorded here). No RAG is needed: a resume fits in one prompt.
- **Alternatives:** Sending the PDF to Gemini directly (handles scanned PDFs, but more tokens and the LLM wrapper is text-only); a Celery worker (the scale-up path, CLAUDE.md 4).
- **Trade-offs:** The task lives in the API process; if Render restarts mid-parse, the status shows "took too long" after 3 minutes and the student presses "Try again".

### Round 3: interviewer per answer (fast), judge per claim (strong), background judging
- **Decision:** Claims = up to 4 projects with the most detail, then internship entries if fewer than 3. The first question of each claim is a template; after each answer a fast-model call (`interviewer_resume.v1`) decides "probe once" or "next step" and writes the question; the server enforces one probe per step and ~2.5 min per claim. When a claim ends, the strong-model judge (`judge_resume.v1`) scores ownership, depth, clarity, honesty (0–25 each) in a background task; closing the round waits for it and judges anything missing.
- **Why:** CLAUDE.md 10 says the judge scores from the transcript; per-claim judging is ~4 strong calls instead of ~15, and background judging hides its latency.

### Round 3 score = 50% absolute + 50% relative, from a comparison over past claims (pgvector)
- **Decision (agreed with the owner, 15 Dec 2026):** Each judged claim is stored in `resume_claim_records` (server-only, RLS on, no browser role access): role, college (student-entered on the resume screen, with a note that it's only used for comparison), project type, stack, claimed ownership, the judge's score and reason, and an embedding of the anonymised project summary (Gemini `gemini-embedding-001`, 768 dimensions, free tier). No names, contact details or raw resume text. For each new claim the server retrieves the 20 most similar past claims for the same role (cosine distance, HNSW index) and takes the student's percentile; the same within their college (needs at least 5 peers). Round 3 = 0.5 × rubric + 0.5 × relative percentile. The relative half stays hidden (score = rubric only) until `RESUME_COMPARE_MIN_INTERVIEWS` (default 50) other interviews exist for the role.
- **Why:** A percentile against similar projects says "how you compare with students who built similar things", which a rubric alone can't.
- **Alternatives:** Rubric only (CLAUDE.md 10 originally); comparing on college alone (too few peers per college).
- **Trade-offs:** Early students' relative scores depend on who came before; the gate and the 50/50 split limit that. College is shown as context and never used as a filter for the main score. Sample-resume interviews and no-AI runs are not stored.

### College: NIRF pick-list, tier comparison groups, and a college factor of 15% (owner's decision)
- **Decision (owner, 15 Dec 2026):** College is picked from `content/colleges.yaml`: 120 colleges with tier (IIT > NIT > IIIT > government > private) and NIRF 2025 Engineering rank (the top 100, plus common IIITs and NITs outside it). Anything else is typed as "Other" and counts as private, unranked; no college entered counts the same. Round 3 = `RESUME_COLLEGE_WEIGHT` (default 0.15, max 0.3, 0 turns it off) × college factor + the rest × (50% rubric + 50% relative, or rubric only while the comparison is hidden). College factor 0–100 = the share of past students for the role whose college ranks below yours (tier, then NIRF rank); until 50 interviews exist it's a fixed scale (IIT 95, NIT 82, IIIT 78, government 65, private 50, plus up to 5 for a good NIRF rank). The answers' percentile is also shown within your college, your tier and each tier above (each needs at least 5 peers). The scorecard shows "College factor X/15" as its own line.
- **Why:** The owner wants the score to reflect how recruiters weigh colleges, while keeping it visible and separate from the answers.
- **Alternatives considered:** College as a comparison group only, with no points (fairer to students from lower-tier colleges; what the scorecard measures is then purely the answers).
- **Trade-offs:** A student's college can move Round 3 by up to 15 points (3 points of the overall score at 20% round weight) regardless of their answers, and it's fixed for that student. Kept configurable and shown openly. Rankings need a yearly update.

### Errors module
- **Decision:** `SessionError` moved to `app/services/errors.py` so the round modules don't import the session manager (no import cycles).

### LLM provider: Ollama Cloud instead of Gemini (15 Dec 2026)
- **Decision:** `LLM_PROVIDER=ollama` is the default. `OllamaLLM` calls Ollama's native `POST /api/chat` (`https://ollama.com` with `Authorization: Bearer $OLLAMA_API_KEY`, or a self-hosted server via `OLLAMA_BASE_URL`) with `format: "json"`, the same one-repair-attempt Pydantic validation and retries as before. Models: `gpt-oss:20b` for the interviewer (fast tier, low reasoning) and `gpt-oss:120b` for twists, checker and judges (strong tier, medium reasoning). Gemini stays selectable with `LLM_PROVIDER=gemini`.
- **Why:** The Gemini free-tier daily quota ran out. gpt-oss models are the cheapest on Ollama's price list (per 1M tokens, Dec 2026: 20b $0.07 in / $0.30 out; 120b $0.15 in / $0.60 out) and follow JSON instructions well.
- **Cost and limits (checked 15 Dec 2026):** Ollama Cloud is not unlimited. Since 31 Aug 2026 the free plan has a small monthly starter allowance on a set of starter models, then pay-as-you-go per token; Pro is $20/month with $60 of credits. 3 concurrent requests on free/pay-as-you-go/Pro (`LLM_MAX_CONCURRENCY=3` matches). A used-up allowance (HTTP 402, or 429 mentioning a usage limit or credits) is not retried and the student sees a clear message. Running models on your own hardware is unlimited.
- **Embeddings:** Ollama Cloud lists no embedding models, so the Round 3 comparison keeps Gemini's embeddings when `GEMINI_API_KEY` is set (a separate quota from chat), or uses an Ollama embedding model on a self-hosted server when `OLLAMA_EMBED_MODEL` is set (e.g. `embeddinggemma`, 768 dims, same column size). With neither, records are stored without a vector and Round 3 uses the rubric score, which is already the case below 50 interviews per role. Vectors from different embedding models are not comparable even at the same size, so switching embedders means re-embedding stored `resume_claim_records` (or clearing their `embedding` column).
- **Alternatives:** OpenAI-compatible `/v1` endpoint (same thing, but the native API lets us set gpt-oss reasoning effort); Groq or OpenRouter free tiers (also rate-limited).
- **Trade-offs:** Real per-token cost after the starter allowance; gpt-oss output quality on the judge has not been measured yet (Phase 8 evals).

### Local Ollama for testing (27 Dec 2026)
- **Decision:** The same `OllamaLLM` runs against Ollama on the owner's laptop (`OLLAMA_BASE_URL=http://localhost:11434`, no key) for free, unlimited test runs. Three opt-in settings make a small local model work: `OLLAMA_NUM_CTX` (local Ollama's default context window cuts the judge and resume prompts), `OLLAMA_THINK` (turn a model's reasoning off for speed) and `OLLAMA_JSON_SCHEMA` (send the Pydantic schema as `format`, so the model must return that exact shape). A read timeout is no longer retried, because a slow model would just redo the same work. `RESUME_COMPARE_STORE=false` keeps test scores and vectors out of `resume_claim_records`, since local runs share the live Supabase database. Steps in docs/local-ollama.md.
- **Why:** The owner wants to test without any API cost. The live deployment is unchanged.
- **Alternatives:** A separate Supabase project for testing (cleanest data separation, more setup); LM Studio or llama.cpp's OpenAI-compatible servers (would need an OpenAI-style client).
- **Trade-offs:** A 9B model judges code noticeably worse than the cloud models; local runs test the flow, not the scoring. Test interviews still appear in the owner's own history.

## Smarter interviewer (27 Dec 2026)

### Principle: the model points, the server checks and decides
- **Decision:** The model marks key points, copies quotes and words questions. Server code verifies the quotes, does the scoring arithmetic and chooses the next question (`services/skill.py`, `services/evidence.py`; both pure functions, no LLM).
- **Why:** The owner tests on a local ~9B model. Small models find things well enough but score inconsistently and can be talked into marks. Logic in code behaves the same on every model.
- **Alternatives:** One larger prompt that decides everything (needs a strong model, can't be unit tested); training our own scorer (no data yet).

### Round 2: scores from verified key points
- **Decision:** `judge_fundamentals.v2` marks each key point covered / partial / missing with the student's exact words. A covered point counts 1 if at least 75% of the quote's content words are in the answer, 0.5 if not. Score = 60% key points + 40% the judge's overall impression; a verified wrong statement costs 2 on the key-point part; with no verified point the score can't pass 3.
- **Trade-offs:** The 60/40 split, the 75% and the cap of 3 are judgement calls, not calibrated (section 12.2 will). Scores aren't strictly comparable with Round 2 scores from before this change.

### Round 2: live skill estimate, topic budget and extra topics
- **Decision:** A probability grid over "levels mastered" (0-4) starts from past scores and this interview's finished topics. When level 1 is at least 90% likely to be passed, the topic opens at level 2 (never the first topic). A miss there brings level 1 back; a pass credits level 1 with the deeper score. The estimate never adds marks by itself. Each topic gets at most an equal share of the time left. If over 2 minutes remain after the planned topics, one more is asked where it reduces the round score's uncertainty most (weight^2 / n(n+1)); a subject's topics are averaged, so it still counts once.
- **Changes CLAUDE.md 9:** "for each topic start at level 1" now has this exception.
- **Evidence:** `evals/interviewer_sim.py`, 1,500 simulated students, 15 minutes: average error of the round score 6.6 -> 5.6 with a consistent judge and 7.7 -> 6.7 with a noisy one; for the strongest third 9.7 -> 6.6 and 11.4 -> 7.8. The middle third got slightly worse (5.1 -> 5.4, 5.6 -> 6.0). Simulation only, not real students.
- **Tried and dropped:** skipping levels in the middle of a topic (no difference).

### Round 2: nudges and memory
- **Decision:** After a weak answer, one fast call writes a nudge aimed at the first missing key point, or challenges a wrong statement. It is replaced by the scripted nudge if it contains half or more of the missing point's new words, repeats a question or isn't one. Key points missed last time are read from past rounds (no new table) and given to the question writer. Weak topics can return after one interview's rest instead of three. `topic_scores` now weights the newest score at least 25%.
- **Cost:** one extra fast call per weak answer.

### Round 3: contradictions, answered steps, time planning
- **Decision:** The same single call per answer also reports later steps already answered and pairs of conflicting statements; the server acts only if the quotes are real. It asks about at most one contradiction per claim. Short, heavily hedged or "we"-only answers are probed even if the model would move on. When the remaining steps don't fit the time, the most telling are kept (your part, skill check, trade-offs, failure, why, scale).
- **Trade-offs:** Real quotes can still be misread as conflicting, so the question is neutral ("help me put those together").

### Round 1: claimed complexity vs code
- **Decision:** If the student claims O(n log n) or better and their code has a loop inside a loop, the interviewer asks once how the claim holds. After submitting, if the claim differs from the judge's complexity, one follow-up asks about it without saying which is right. Loops are found by a small scanner; code is never run.
- **Trade-offs:** Nested loops can be linear (sliding window), so it only asks. Function calls that hide a loop aren't noticed.

### Interviewer answers the student (27 Dec 2026)
- **Problem:** In the coding chat the prompt only told the model to ask questions, so "can i ask u questions" got another question and "are u automated" got the previous line again. In follow-ups and Rounds 2-3 a student's question was graded as an answer.
- **Decision:** `interviewer_coding.v2` classifies the latest message (question, confused, meta, help, approach, progress) before writing the reply. It now also sees the examples and constraints. Server code rejects a reply that repeats an earlier line or talks as the candidate, retries once, then uses a plain line for that intent. In follow-ups and Rounds 2-3, a message that looks like a question goes to `interviewer_aside.v1`; if it isn't an answer it is replied to, not graded, and the question stays open.
- **Trade-offs:** One extra fast call on messages that look like questions. The model can misclassify an answer phrased as a question; the prompt leans towards "answer". The timer keeps running during asides. `evals/chat_check.py` runs real chats through the configured model.
- **Approach check:** on qwen3.5:4b the interviewer argued with a correct approach about half the time; blocking objections then made it approve wrong ones. So when the student explains an idea, a separate call (`approach_check.v1`) gets the reference solution and applies the student's idea to an example whose answer we know. Code compares the output. Only if the verdict and the example agree does the interviewer accept the idea or doubt it; otherwise it asks the student to trace the example, which is a fair question either way. If their answer matches, the idea is accepted; after two tries they are told to code it. Cost: two extra calls on messages that explain an approach.
- **Planning steps in code (`services/planning.py`):** abf's chat got stuck: the model asked for the complexity and the same example again and again and never said to start. Now the server reads the conversation and picks the next step: check the idea, trace the example, complexity if not given, one probe of the claim, then "start coding". Each happens at most once, and the student can start at any time. After that it asks nothing more until there is code; it only answers. The model only words the step; a line that does something else is retried, then replaced by a fixed line. The step is worked out from the saved chat, so there is no new state to store. Trade-off: steps are recognised by wording, so an unusual phrasing can be rejected and replaced by the fixed line. The probe is asked if the claim is slower than the best solution, or looks too fast for an idea that visits every element.

## Running submitted code for real (27 Dec 2026)

### Real test results decide correctness, not the AI
- **Problem:** a correct C++ binary search got 5/35. The local 4B model traced it wrongly on 5 of 8 inputs, claimed it finds the last index, and traced one input twice with different results. Separately, the problem had a wrong expected answer (`a = [90, 75, 60], x = 80` says -1, but 75 <= 80 so it is 1): the twist and its checker were both worked out by hand by the same model.
- **Decision:** the sandbox planned for Phase 8 is built now. Tests decide correctness, edge cases and `fully_correct`. The AI keeps what tests can't tell. Twists are checked by running two independent solutions.
- **Who chose:** recommended in the project thread and approved to go ahead by the project coordinator, pending the owner's review of the pull request.
- **Alternatives:** more AI double-checks (fewer wrong verdicts, more "not sure", still guesses); a hosted execution API (a paid service that sees student code); Docker per run (stronger isolation and every language, but not available on Render's normal plans or by default on a laptop).

### Sandbox: WebAssembly in a separate Node process
- **Decision:** `api/runner` (Node 22+). C++ is compiled by clang, itself WebAssembly (`@yowasp/clang`); Python is CPython 3.11 (`@runno/sandbox`); JavaScript is QuickJS (`quickjs-wasi`). Files are in memory only (`@bjorn3/browser_wasi_shim`). Versions are pinned.
- **Isolation:** WebAssembly has no way to reach files, the network or other processes. Memory is capped at 256 MB and each case at 3 s. The Node process gets no environment variables, so no keys, and Node's permission model limits it to reading its own folder. Expected answers are never sent to it.
- **Trade-offs:** about 220 MB of packages. Compiling C++ takes 3 to 4 s and about 450-500 MB of memory, too much for Render's free 512 MB, so `render.yaml` enables only Python and JavaScript there; C++ on the live site is still read by the AI. No Java. `long` is 32-bit in this target, so it is widened to `long long` first. C++ `try`/`catch` isn't supported and falls back to the AI.
- **Limits:** 7 to 9 tests can miss a rare bug, and slow code is judged by the AI's complexity estimate, not by timing.
- **Checked on:** all 60 bank variants, where every reference solution passes its own tests in the sandbox and the C++ and JavaScript wrappers work for every signature.
- **Tried on the owner's laptop (27 Dec 2026):** `evals/judge_check.py` with the local 4B model gave the right verdict on all 5 submissions in both runs; the reported code got 35/35.

### Efficiency points come from the rubric
- **Decision:** the AI names the time and space complexity; code turns that into points (optimal 20, worse space 15, one class slower 12, slower still 5). The AI's own number is used only for a complexity we don't recognise. The judge now also gets the problem's constraints.
- **Why:** on the laptop run the AI called the reported solution optimal and still gave it 15/20, and gave the same wrong code 5 and then 12. Without the constraints it also guessed that a sorted list might not be sorted.
- **Trade-offs:** if the AI names the wrong complexity, the points are still wrong.

### AI twists change the story only, unless switched on
- **Problem:** on the laptop's 4B model, `evals/twist_check.py` accepted 3 of 6 new problems and one had wrong answers. It asked for the last index, but both AI solutions returned the first, so they agreed.
- **Decision:** `TWIST_RULE_CHANGES=false` by default: only the story changes, and the verified original solution must agree. With it on, the writer's own expected outputs must match too. The second solution is written under a neutral function name, because "first_index_desc" hinted at the old rule.
- **Trade-offs:** less variety until a stronger model has been measured. The bank's own variants already contain verified rule changes. Changes CLAUDE.md 8.1.

## Phase 6: voice (27 Dec 2026)

### Browser speech, not a paid service
- **Decision:** speech to text and text to speech use the Web Speech API in Chrome and Edge. Both sit behind small interfaces (`Listener`, `Speaker`).
- **Who chose:** proposed in the project chat as the free way to test; the owner then said to do Phase 6. CLAUDE.md asked for options first, so they are recorded here and can be revisited.
- **Options** (streaming speech to text, list prices from [AssemblyAI's comparison](https://assemblyai.com/blog/speech-to-text-api-pricing), Nov 2026; a competitor's page, so check before buying):

| Option | Cost | For | Against |
|---|---|---|---|
| Browser (chosen) | Free | No key, no server work | Chrome and Edge; accuracy and limits out of our hands; audio may go to Google or Microsoft |
| AssemblyAI or Deepgram | about $0.30 to $0.46 per hour, with $50 and $200 free credit | Works in every browser; services like Deepgram Flux are built to detect the end of a turn | Paid; needs a WebSocket on the server; text to speech costs extra |
| Whisper on our own computer | Free per use | Audio stays with us | Competes with the local LLM for the 8 GB graphics card; not real streaming |

- **Changes CLAUDE.md:** no `/ws/sessions/{id}` yet. The browser does the audio, so answers go over the same REST calls as typed ones. `user_audio_chunk` and `ai_audio_chunk` aren't needed until a paid service is chosen.
- **Not used:** Chrome's newer on-device recognition. Its [launch notes](https://groups.google.com/a/chromium.org/g/blink-dev/c/VNOok2dbmHM) say partial results weren't supported, and both the live text and the end-of-answer rule need them. Worth another look for privacy.

### An answer ends after a pause, and the student picks how long
- **Decision:** 1.3, 2 (default) or 3.5 seconds of silence, plus 2 more if the last word leaves the sentence open. The bar shows the pause running out, and talking resets it.
- **Alternatives:** push to talk (exact, but not like an interview); letting the AI decide (another call and more delay).
- **Trade-offs:** the 1.8 s target is out of reach at the default. A cut-off answer is marked, so being patient matters more. The numbers are judgement calls to tune on real `voice_turn` logs.

### Interrupting is decided from words, not loudness
- **Decision:** the interviewer stops when at least three recognised words aren't in the line it is reading, or on "wait" or "stop", Esc or the button.
- **Why:** on laptop speakers the mic hears the interviewer, so loudness alone would make it interrupt itself.
- **Trade-offs:** it reacts a second or so after you start talking. If you begin by repeating the question's own words, those may be dropped.

### Judges are told the answer was spoken
- **Decision:** `SpokenLLM` adds `spoken_answer.v1` to every AI call of a voice interview. Common complexity phrases are fixed in the browser before that, because server rules look for `O(n)`.
- **Alternatives:** a separate AI call to clean up the transcript (slower, and it could quietly improve the answer).
- **Trade-offs:** answers typed in a voice interview get the same benefit of the doubt. Its effect on scores hasn't been measured (Phase 8 evals).

### Timing is logged, not stored
- **Decision:** the browser measures last word to first sound and posts it; the API writes one log line per turn.
- **Trade-offs:** no history or chart until Phase 8, but no database change now.
