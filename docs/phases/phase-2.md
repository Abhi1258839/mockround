# Phase 2: Backend, database, login, deploy

## What was built

MockRound now has a real backend. Every screen reads from and writes to it, and you sign in with Google.

| Piece | Where | What it does |
|---|---|---|
| Database schema | `supabase/migrations/…_schema.sql` | All tables from CLAUDE.md section 6, plus a trigger that creates your profile when you first sign in |
| Row Level Security | `supabase/migrations/…_rls.sql` | Who can read and write which rows, and which columns of the problem bank are hidden |
| Seed data | `supabase/seed.sql` (generated) | 5 verified problem variants, and `seed_demo_history()`, which adds one fake past interview to an account |
| One-paste setup | `supabase/setup_all.sql` (generated) | Every migration plus the seed, to paste into Supabase's SQL editor |
| Roles and topics | `content/roles.yaml`, `content/topics/*.yaml` | Role → subjects with weights; one topic per subject with a 4-level ladder and key points |
| API | `api/` (FastAPI) | Every endpoint in section 7, a public `/roles`, JWT checks, scoring, tests |
| Login | `web/proxy.ts`, `web/app/login`, `web/app/auth/callback` | Google sign-in through Supabase Auth; signed-out visitors are sent to `/login` |
| Frontend on the API | `web/lib/api.ts` and every page | No more mock data. Interview state that is scored lives on the server |
| Deploy config | `render.yaml` | Render Blueprint for the API (free plan, Singapore region) |

### What's real now, and what's still a placeholder

- **Real:** sign-in; your sessions, rounds, submissions, scorecards, topic scores, resumes and experiences are stored in Postgres; the server picks 2 verified variants per interview (one easy or medium, one medium, avoiding ones you've seen); hints are revealed one at a time by the server (the browser never has the hint text in advance); round timers start on the server; all scoring arithmetic and the cutoff run on the server; Home, Progress and Practice are computed from your data; the 3-interviews-a-day limit is enforced.
- **Placeholder until later phases:** the judge (Phase 4) gives a fixed, clearly labelled review if you wrote at least 3 real lines of code, and 0 if you didn't; the interviewer's replies are still scripted in the browser (Phase 4); Round 2 still counts an 8+ word answer as good and Round 3 scores by the number of answers (Phase 5); an uploaded resume is stored but not parsed, so Round 3 uses a sample resume (Phase 5); the scorecard's strengths and fixes are simple rules, and moments and filler words are empty (Phase 7).

## How the pieces connect

```
Browser (Next.js on Vercel)
  proxy.ts ── checks the Supabase session cookie on every page; no session → /login
  lib/api.ts ── fetch(API_URL + path, Authorization: Bearer <Supabase access token>)
        │
        ▼
FastAPI on Render  (api/app)
  auth.py ── verifies the token with Supabase's public key (JWKS), gets your user id
  routers/ ── thin: parse the request, call a service, return a Pydantic model
  services/ ── session_manager (interview rules), scoring, dashboard, resumes, experiences
  db/pool.py ── asyncpg pool; reads your data "as you" so RLS applies, writes scores as the server
        │
        ▼
Supabase: Postgres (tables + RLS) · Auth (Google) · Storage (resumes bucket)
```

### Walking through one request: pressing Submit on problem 1

1. **Browser.** `CodingPage.submit()` calls `api.submit(sessionId, {problemIndex: 0, language, code, approachGiven})`. `lib/api.ts` gets the current access token from the Supabase browser client and sends `POST /sessions/{id}/submit` with `Authorization: Bearer <token>`.
2. **CORS.** The browser first checks that the API allows requests from the Vercel origin. `CORSMiddleware` answers from `CORS_ORIGINS`.
3. **Auth.** `get_current_user` reads the header. The token is a JWT signed by Supabase with its private key. We fetch Supabase's public keys once (`/auth/v1/.well-known/jwks.json`, cached 10 minutes), check the signature, the expiry, the audience (`authenticated`) and the issuer, and take your user id from `sub`.
4. **Rules.** `session_manager.submit_code` opens a transaction and locks your session row (`select … for update`, so a double click can't submit twice). It checks the session is yours, the coding round is in progress, this is the current problem, and it hasn't been submitted.
5. **Judge.** It loads the variant (including server-only fields) and calls `judge_stub.placeholder_review`. In Phase 4 this becomes the real LLM judge with the same output shape.
6. **Store.** It inserts a `code_submissions` row with the review, the explanation score so far and the problem score, and moves the round's stage to `review`. The transaction commits.
7. **Back in the browser.** The review is returned; the page reloads the session view (`GET /sessions/{id}`) and the interviewer starts the follow-up questions. When you press "Go to problem 2", `POST /sessions/{id}/next` records how many follow-ups you answered and recomputes the score on the server.

## JWT, RLS and CORS, simply

- **JWT (JSON Web Token).** After Google sign-in, Supabase gives the browser a short-lived token: a small JSON object (`sub` = your user id, `exp` = expiry, …) plus a signature. Anyone can read it, but only Supabase can sign it. Our API checks the signature with Supabase's public key, so it can trust the user id without asking Supabase on every request.
- **RLS (Row Level Security).** Rules inside Postgres that filter rows per user, e.g. "you can select a session only if `user_id = auth.uid()`". The browser's public key can talk to Supabase directly, so without RLS anyone could read everyone's data. We go further: the browser can only **read** its own scored data, never write it, otherwise a student could give themselves 100. Column grants hide the reference solution, tricky inputs, follow-up key points and hints even from signed-in users. Our API also reads your data "as you" (it switches to the `authenticated` role with your user id inside the transaction), so a missing `WHERE` in our own code can't leak someone else's rows.
- **CORS (Cross-Origin Resource Sharing).** Browsers block a page on one origin (the Vercel site) from reading responses from another origin (the Render API) unless the API says it's allowed. `CORS_ORIGINS` lists the allowed sites. It protects users' browsers; it is not authentication (curl ignores it), which is why every endpoint also checks the JWT.

## Run and test it locally

API (needs Python 3.12 and [uv](https://docs.astral.sh/uv/)):

```bash
cd api
uv sync
uv run pytest            # 34 tests. DB tests need a local Postgres; they're skipped without one
uv run ruff check . && uv run mypy app tests
cp ../.env.example .env  # fill in DATABASE_URL, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
uv run uvicorn app.main:app --reload    # http://localhost:8000/docs
```

The integration tests create a throwaway database, apply `supabase/tests/supabase_shim.sql` (the few Supabase pieces we rely on: roles, `auth.users`, `auth.uid()`), every migration and the seed, then test RLS and the full interview through the API. Point them at your Postgres with `TEST_DATABASE_ADMIN_URL=postgresql://user:pass@localhost:5432/postgres`.

Web:

```bash
cd web
npm install
cp ../.env.example .env.local   # the NEXT_PUBLIC_* lines
npm test && npm run lint && npm run build
npm run dev
```

Seed data is generated: edit `supabase/seed_src/variants.py`, then run `python3 -I supabase/seed_src/build_seed.py`. It checks each reference solution against a brute force on 300 random inputs and computes the tricky inputs' expected outputs before writing `seed.sql` and `setup_all.sql`.

## Deploy (what you click)

You need accounts on Supabase, Google Cloud, Render and Vercel (all free tiers). About 20 minutes.

**1. Supabase (database, login, storage)**
1. supabase.com → New project. Region: Mumbai (`ap-south-1`). Save the database password.
2. SQL Editor → New query → paste all of `supabase/setup_all.sql` → Run.
3. Project settings → API keys: copy the **publishable** key and the **secret** key. Copy the project URL (`https://<ref>.supabase.co`).
4. Connect (top bar) → **Session pooler** → copy the URI, put your password in it, and add `?sslmode=require` at the end. (The direct connection is IPv6-only, which Render can't reach.)

**2. Google sign-in**
1. console.cloud.google.com → create a project → Google Auth Platform → set up the consent screen (app name MockRound, External).
2. Clients → Create client → Web application. Authorized redirect URI: `https://<ref>.supabase.co/auth/v1/callback`. Copy the client ID and secret.
3. Supabase → Authentication → Sign In / Providers → Google → enable, paste the ID and secret.
4. Supabase → Authentication → URL Configuration: Site URL = your Vercel URL. Redirect URLs: add `https://<your-vercel-domain>/**` and `http://localhost:3000/**`.

**3. Render (API)**
1. render.com → New → Blueprint → pick the `mockround` repo. It reads `render.yaml`.
2. Fill in `DATABASE_URL` (step 1.4), `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (the secret key), `CORS_ORIGINS` = your Vercel URL (e.g. `https://mockround.vercel.app`). For Vercel preview links, set `CORS_ORIGIN_REGEX` to `^https://mockround-[a-z0-9-]+\.vercel\.app$` (adjust to your project name).
3. Deploy. Check `https://<your-api>.onrender.com/health` returns `{"status":"ok"}`.

**4. Vercel (web)** — your existing project
1. Settings → Environment Variables (Production and Preview): `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `NEXT_PUBLIC_API_URL` = the Render URL.
2. Redeploy (Deployments → … → Redeploy), since `NEXT_PUBLIC_*` values are baked in at build time.

**5. Try it.** Open the Vercel URL → Continue with Google → Home. Optional: give your account a fake past interview so Home and Progress aren't empty: SQL Editor → `select public.seed_demo_history(id) from auth.users where email = 'you@gmail.com';`

Note: Render's free plan sleeps after 15 minutes idle. The first request after that takes about a minute; the app shows "It may be waking up" and Try again.

## Five interview questions about this phase

**1. Why does the API verify the JWT itself instead of calling Supabase for every request?**
Because the token is signed with Supabase's private key and we can check the signature with the public key from the JWKS endpoint. That costs no network call per request (keys are cached for 10 minutes), so it's fast and doesn't make Supabase a bottleneck. We still check expiry, audience and issuer, and reject `alg: none` and unexpected algorithms. The trade-off: a token stays valid until it expires (about an hour) even if the user signs out; for this app that's fine. If we needed instant revocation we'd check a session table or call Supabase's `/auth/v1/user`.

**2. You have RLS. Why does the API also filter by `user_id`, and why can't the browser write scores?**
Defence in depth. The API filters by `user_id` and also runs user reads as the `authenticated` role with the user's id, so RLS catches a bug in our own SQL. The browser can't write `rounds`, `code_submissions`, `scorecards` or `topic_scores` at all because the publishable key is public: anyone can open DevTools and call Supabase directly. If RLS allowed inserts, a student could insert a score of 100. So scored data is written only by the API, after it applies the rules.

**3. How do you stop students seeing the reference solution, when they can query `problem_variants` directly?**
RLS filters rows, not columns. So we revoke `select` on the whole table from the browser roles and grant `select` only on safe columns (title, statement, examples, constraints, starter code, complexity). Selecting `reference_solution`, `tricky_inputs`, `followups` or `hints` fails with "permission denied", and a test checks this. RLS additionally hides unverified variants. Hints are revealed by `POST /hint`, one at a time, and the server counts them.

**4. Why is interview state in Postgres now if CLAUDE.md says live state belongs in Redis?**
Phase 2 has only request/response endpoints, a few per minute per user, so Postgres handles it easily and we don't run another service yet. The rules live in `session_manager.py`, not in the storage layer. In Phase 4 the WebSocket interviewer needs fast, frequent reads and writes (code snapshots every 10 s, streamed turns, timers) from any API instance, which is what Redis is for. We'll keep Postgres as the durable record and Redis as the live state.

**5. What happens when two requests for the same session arrive at once (e.g. a double-clicked Submit)?**
Every state-changing endpoint opens a transaction and locks the session row with `SELECT … FOR UPDATE`. The second request waits until the first commits, then sees the stage is already `review` and gets 409 "already submitted". The frontend also disables buttons while a request is in flight, but the server is what guarantees it.

## What would break at scale, and how we'd fix it

- **Render free plan sleeps** and has 512 MB RAM and a shared CPU. First request after idle takes ~1 minute. Fix: paid instance ($7/month) or a scheduled ping before demo days; scale horizontally once it's stateless (it is).
- **Database connections.** Each API instance opens up to 10 connections through the Supabase session pooler, which has a per-project limit (around 15–60 on small plans). Fix: Supabase's transaction pooler (port 6543; we already set `statement_cache_size=0` for it) and fewer connections per instance.
- **Dashboard queries** (`/home`, `/progress`, `batch_stats`, `batch_rank`) scan a user's scorecards and the whole week's sessions. Fine for thousands of rows; at 100k+ sessions `batch_stats` should become a materialized view refreshed every few minutes, and `/home` should be cached per user in Redis (Phase 8).
- **Picking variants** loads every verified variant into memory per new interview. With ~500 variants that's fine; at 10k we'd pick in SQL (`order by random()` within difficulty, excluding seen ids).
- **Resume uploads** go through the API (5 MB max) to Storage. At scale, the browser should upload straight to Storage with a signed upload URL, and the API should only record it.
