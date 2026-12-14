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
