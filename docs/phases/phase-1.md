# Phase 1: Frontend with fake data

## What was built

Every screen from CLAUDE.md section 3 is now a working web page that uses fake data. You can click through a full interview from start to finish.

| Screen | URL | Notes |
|---|---|---|
| Home | `/home` | Readiness, start card, weak spots, recent interviews, batch strip |
| Setup | `/interview/setup` | Role, difficulty, rounds, resume upload (kept in the browser), voice/text, language |
| Coding | `/interview/{id}/coding` | Problem panel, Monaco editor, interviewer chat, hints 0/3, 45-min timer. On a phone it shows "works best on a laptop" |
| Review + follow-ups | same URL, after Submit | Rubric table, traced inputs, confidence, 4 follow-up questions, live score |
| Round result | same URL, after problem 2 | Scores, average vs cutoff, cleared / not cleared with the 2 biggest reasons, practice-mode option |
| Fundamentals | `/interview/{id}/fundamentals` | Subject chips, 4-level depth meter, nudge then move on, Skip topic, 15-min timer |
| Resume | `/interview/{id}/resume` | Parsed resume with the project under discussion highlighted, 7-step ladder, 10-min timer |
| Scorecard | `/interview/{id}/scorecard` | Overall + verdict, round tiles, strengths, fixes, moments |
| Progress, Practice, Experiences | `/progress`, `/practice`, `/experiences` | Sample data. Experiences is a placeholder until Phase 7 |

What's real and what's fake:

- **Real:** the screens and components, the navigation and the order of rounds, the timers, the hint counter and its penalty, the scoring arithmetic and the cutoff rule (all unit tested), and saving the session across a page refresh.
- **Fake:** the problems, the judge's review, and the interviewer's replies, which are scripted and shown a few letters at a time to look streamed. Round 2 counts an answer of 8 or more words as good. Round 3's score goes up with each answer. The scorecard's strengths, fixes and moments are sample text.

## How the pieces connect

```
web/
  app/(main)/...            Home, Practice, Progress, Experiences (share the TopBar layout)
  app/interview/setup        creates a session and saves it to sessionStorage
  app/interview/[sessionId]/layout.tsx   reads the id, wraps pages in SessionProvider
       coding/ fundamentals/ resume/ scorecard/   the rounds
  components/ui/             Card, Button, Badge, ProgressBar, Icon
  components/interview/      SessionProvider, RoundHeader, ProblemPanel, CodeEditor,
                             InterviewerPanel, RubricTable, RoundResult, DepthMeter,
                             TopicTabs, ResumeView, LadderBar, MicLevel, MobileNotice
  lib/types.ts               shared types (match the judge JSON in section 8.3)
  lib/mock/                  all fake data
  lib/interview/             session state, flow, scoring rules, hooks (+ tests)
```

### Walking through one request: pressing Submit on problem 1

1. **Setup** (`app/interview/setup/page.tsx`): when you click Start interview, `createSession()` builds the initial state. It holds your config, two empty problem slots, and empty Round 2 and 3 state. `saveSession()` writes it to `sessionStorage` under `mockround.session.mock_xxxx`. Then `firstPath()` sends you to `/interview/mock_xxxx/coding`.
2. **Layout** (`app/interview/[sessionId]/layout.tsx`): it reads `sessionId` from the URL inside `<Suspense>`, because Next.js 16 needs request-time data behind a boundary. It then renders `SessionProvider`, which loads the state from `sessionStorage` and exposes `session` and `update(fn)` to every page below it.
3. **Coding page**: on first open it records `roundStartedAt.coding = now`. `useCountdown` then computes time left from that start time, so a refresh doesn't reset the clock. The interviewer asks the approach question through `useScriptedReply().say()`, which streams the text and then saves it to the transcript.
4. **Submit**: `update()` marks the problem submitted and switches the stage to `"review"`. Every `update()` also writes to `sessionStorage`. The interviewer then streams follow-up question 1.
5. **Review**: `RubricTable` shows the mock judge review (`MOCK_REVIEWS[0]`, same shape as section 8.3). The score shown is `problemScoreFor()`, which is correctness + efficiency + edge cases + code quality, plus the explanation score (5 for giving your approach and 5 for each follow-up answered), minus 5 for each hint (at most −15). It updates as you answer.
6. **After problem 2**: `codingRoundResult()` applies the cutoff. You need an average of at least 60 (or 70 for the top-company setting) **and** at least one fully correct problem. If you clear it, you continue to Round 2. If not, you see the two biggest reasons and can continue in practice mode.

In Phase 4, step 1 becomes `POST /sessions`, steps 2–3 read state from Redis over the WebSocket, and step 4 becomes `POST /sessions/{id}/submit`, which calls the real judge. The components stay the same.

## Run and test it locally

You need Node.js 20.9 or newer (22 recommended).

```bash
cd web
npm install
npm run dev          # open http://localhost:3000 (redirects to /home)
```

Checks:

```bash
npm test             # 17 unit tests: scoring, cutoff, flow, session
npm run lint
npm run typecheck
npm run build        # production build
```

Manual test script:
1. Go to Home and click **Start interview**. On Setup, keep the defaults and click **Start interview**.
2. Answer the approach question in the chat (press Enter to send). Type some code. Click **Hint** once and see 1/3. Click **Submit**.
3. Answer a follow-up, click **Next question**, and watch the Explanation row and the Score go up. Click **Go to problem 2**.
4. Submit problem 2 and click **See round result**. Problem 2 is the one with a bug, so if you skip the follow-ups and take hints you can see the "Not cleared" version.
5. In Fundamentals, a long answer goes one level deeper. A short one gets a nudge, then the interviewer moves on. Try **Skip topic**.
6. In Resume, a very short answer gets "Can you be more specific?". Watch the ladder move forward.
7. Use **End interview** at any point to jump to the scorecard. Refresh the page mid-round and check that the state and the timer survive.
8. Shrink the window to 390px wide. Home, Setup, Fundamentals, Resume and Scorecard should fit, and Coding should show the laptop message.

## What would break at scale, and how we'd fix it

- **State lives in the browser tab.** Two tabs or two devices can't share an interview, and a student could edit their own score in devtools. *Fix (Phase 4):* the server owns state in Redis and the browser only renders it.
- **Timers use the browser clock.** Changing the system time changes the timer. *Fix:* the server stores the start time and sends `round_state` with time left. The client only displays it.
- **Monaco is several MB.** On slow hostel Wi-Fi the coding screen can take a while on first load. *Fix:* it is already loaded only on that screen. We can also preload it from the Setup page while the student is choosing options, and serve it from a CDN with long cache headers (Vercel does this).
- **Mock data is bundled into the JavaScript.** That's fine with 2 problems, but not with 500 variants. *Fix (Phase 2):* fetch from the API, and never send reference solutions, tricky inputs or follow-up key points to the browser (section 14).
- **Scripted replies have no latency or failure.** Real LLM calls will be slow sometimes and fail sometimes. *Fix (Phase 4):* show "Reconnecting", pause the timer, and retry with backoff (section 13).

## 5 interview questions about this phase

**1. Why store the round's start time instead of counting down a number every second?**
A counter running in the browser drifts. A tab in the background is throttled, a sleeping laptop stops it, and a refresh resets it. If you store when the round started and compute `duration − (now − start)`, the time left is always correct, it survives a refresh, and it's the same model the server will use to enforce timers later. The only thing you trust is the clock, and in Phase 4 that moves to the server.

**2. Why is the Monaco editor loaded with `next/dynamic` and `ssr: false`?**
Monaco needs `window` and the DOM, so it can't render on the server. It's also several megabytes. With a dynamic import, the code is split into its own chunk that only the coding screen downloads, and Home, Setup and the other rounds stay light. We also bundle Monaco instead of loading it from a CDN, so it still works on networks that block jsdelivr.

**3. The scoring is fake in Phase 1. Why write unit tests for it?**
Only the *inputs* are fake (the judge's review). The *rules* are real: −5 per hint capped at −15, the cutoff needing both an average and one fully correct problem, and the 50/30/20 weights renormalised when a round is skipped. These are easy to get subtly wrong, for example forgetting the "one fully correct" condition. Testing them as pure functions now means that when they move to the API in Phase 4, we move the tests with them and know nothing changed.

**4. How does the page survive a refresh without a backend?**
`SessionProvider` keeps the interview state in React state and writes every change to `sessionStorage`. On load it reads the state back using the session id from the URL. We chose `sessionStorage` over `localStorage` so an interview belongs to one tab and doesn't leak into later visits. The trade-off is that a new tab can't open the same interview. That's acceptable until the server owns state.

**5. Why build the whole frontend with fake data before building the backend?**
It lets us test the product (does the flow make sense, are the screens clear) before spending time on infrastructure. It also fixes the *contract*: the components already expect the judge JSON from section 8.3, streamed AI text and a round state with a timer. So Phase 2 and Phase 4 just need to produce data in that shape. The risk is building UI for data that turns out different. We reduce that by typing everything in `lib/types.ts` to match the spec.
