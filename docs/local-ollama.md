# Run MockRound on your own computer with a local Ollama model

This runs the API and the website on your laptop, with every AI call going to Ollama on the same
laptop. It costs nothing per call and has no quota. The live site (Vercel + Render) stays on its own
settings and is not affected.

What you still use from the cloud: your Supabase project, for login and the database. Your local
test interviews are saved there under your account, like any other interview.

Commands below are for Windows PowerShell. On a Mac or Linux they are the same apart from
`copy` (use `cp`).

## 1. One-time setup

1. **Ollama.** Install it from ollama.com if it isn't already. It runs in the background on
   `http://localhost:11434`. In PowerShell, find the exact name of your model:
   ```powershell
   ollama list
   ```
   Use the name in the `NAME` column exactly, tag included (for example `qwen3.5:9b`).
2. **uv** (runs the Python API):
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
3. **Node.js 22 or newer** (runs the website and the code sandbox), from nodejs.org.
4. Get the code:
   ```powershell
   git clone https://github.com/Abhi1258839/mockround.git
   cd mockround
   ```

5. Install the sandbox that runs submitted code (about 220 MB):
   ```powershell
   cd api\runner
   npm ci
   cd ..\..
   ```
   Without this step the AI only reads the code and will often misjudge it on a small model.

## 2. API settings: `api\.env`

```powershell
copy .env.example api\.env
```

Open `api\.env` and set these. Copy the Supabase values from Render (or from Supabase > Project
settings), and leave everything else as it is.

```ini
DATABASE_URL=...                      # same as in Render
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=...          # same as in Render
CORS_ORIGINS=http://localhost:3000

# Local Ollama, no key needed
LLM_PROVIDER=ollama
OLLAMA_API_KEY=
OLLAMA_BASE_URL=http://localhost:11434
LLM_MODEL_FAST=qwen3.5:9b              # the name from `ollama list`
LLM_MODEL_STRONG=qwen3.5:9b            # same model for judging
LLM_MAX_CONCURRENCY=1                  # a laptop runs one request at a time anyway
LLM_TIMEOUT_SECONDS=300                # a 9B model on a laptop can take a minute or more for the judge
OLLAMA_NUM_CTX=16384                   # Ollama's default window is too small for the judge and resume prompts
OLLAMA_THINK=false                     # skip the model's reasoning step: much faster on a laptop
OLLAMA_JSON_SCHEMA=false               # plain JSON scored correctly on qwen3.5:4b; forced shape timed out once
TWIST_BUDGET_SECONDS=240               # time allowed to make a live twist; after that the verified problem is used
DAILY_INTERVIEW_LIMIT=100

# Keep test runs out of the Round 3 comparison data
GEMINI_API_KEY=
OLLAMA_EMBED_MODEL=
RESUME_COMPARE_STORE=false
```

Why the last three: Round 3 compares each student with past students' judged answers. Scores from a
9B test model, or vectors from a different embedding model, would skew that comparison for real
users, so local runs don't save them.

## 3. Website settings: `web\.env.local`

```powershell
copy .env.example web\.env.local
```

Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` to the same values as in
Vercel, and keep `NEXT_PUBLIC_API_URL=http://localhost:8000`.

Google sign-in already allows `http://localhost:3000/**` as a redirect (set up in Phase 2). If
sign-in sends you back to the live site, add it under Supabase > Authentication > URL Configuration
> Redirect URLs.

## 4. Run it (two PowerShell windows)

```powershell
# window 1: the API
cd mockround\api
uv run uvicorn app.main:app --reload
```
Look for `llm provider=ollama enabled=True` and `code runner on: cpp, python, javascript` in the first lines.

```powershell
# window 2: the website
cd mockround\web
npm install
npm run dev
```

Open http://localhost:3000, sign in, and start an interview.

## If something goes wrong

| What you see | What to change |
|---|---|
| "The AI model ... isn't available on this server" | `LLM_MODEL_FAST` / `LLM_MODEL_STRONG` don't match `ollama list` exactly. |
| "The AI took longer than 300 seconds" | Raise `LLM_TIMEOUT_SECONDS`, or lower `OLLAMA_NUM_CTX` to 8192 if the laptop is short on memory. |
| Replies very slow, fans loud | Normal for the judge on a laptop. `OLLAMA_THINK=false` is the biggest speed-up; a smaller model for `LLM_MODEL_FAST` also helps. |
| "The AI is busy right now" with JSON errors in the API window | Try `OLLAMA_JSON_SCHEMA=false`. Some models handle the forced shape badly. |
| Problems are never twisted | The twist took longer than `TWIST_BUDGET_SECONDS`, so the verified problem was served. Raise it, or set `LIVE_TWISTS=false` to skip twists while testing. |

## What to expect from a 9B model

The app works the same way, but the interviewer and the written feedback are weaker than gpt-oss-120b or
Gemini. Whether C++, Python or JavaScript code is correct doesn't depend on the model: it is really run.
Java is still read by the AI, so don't trust its Java scores. To check the judge on your model:

```powershell
cd api
uv run python ..\evals\judge_check.py
```
