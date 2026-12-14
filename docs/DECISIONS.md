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
