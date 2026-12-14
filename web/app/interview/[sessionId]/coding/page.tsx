"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useRoundGuard, useSession } from "@/components/interview/SessionProvider";
import { RoundHeader } from "@/components/interview/RoundHeader";
import { ProblemPanel } from "@/components/interview/ProblemPanel";
import { CodeEditor } from "@/components/interview/CodeEditor";
import { InterviewerPanel } from "@/components/interview/InterviewerPanel";
import { RubricTable } from "@/components/interview/RubricTable";
import { RoundResult } from "@/components/interview/RoundResult";
import { MobileNotice } from "@/components/interview/MobileNotice";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { api, ApiError } from "@/lib/api";
import { useCountdown, useScriptedReply } from "@/lib/interview/hooks";
import { currentPath, nextRound, roundNumber, roundPath, ROUND_LABEL, ROUND_MINUTES, toMillis } from "@/lib/interview/flow";
import { newId, type LocalProblem, type LocalState } from "@/lib/interview/session";
import { explanationEstimate, FOLLOWUPS_PER_PROBLEM, hintPenalty, MAX_HINTS } from "@/lib/interview/display";
import { APPROACH_QUESTION, SOLVE_LAST, SOLVE_LINES } from "@/lib/interview/scripts";
import type { Language } from "@/lib/types";

const LANG_LABEL: Record<Language, string> = { cpp: "C++", java: "Java", python: "Python", javascript: "JavaScript" };

function withProblem(s: LocalState, i: number, fn: (p: LocalProblem) => LocalProblem): LocalState {
  const problems = [...s.coding.problems];
  problems[i] = fn(problems[i]);
  return { ...s, coding: { problems } };
}

export default function CodingPage() {
  const router = useRouter();
  const { server, setServer, local, update, advance } = useSession();
  const onRound = useRoundGuard("coding");
  const coding = server.coding!;
  const i = coding.current;
  const sp = coding.problems[i];
  const problem = sp.problem;
  const ps = local.coding.problems[i];
  const { streaming, say, busy } = useScriptedReply();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const asked = useRef<string | null>(null);
  const closing = useRef(false);

  const startedAt = toMillis(coding.startedAt);
  const msLeft = useCountdown(startedAt, ROUND_MINUTES.coding, coding.stage === "result");
  const n = roundNumber(server.rounds, "coding");
  const next = nextRound(server.rounds, "coding");
  const nextLabel = next ? `Continue to Round ${n + 1}` : "See your scorecard";
  const starter = (lang: Language) => problem.starterCode[lang] ?? "";

  /** Run a server call, show its error, and block double clicks. */
  async function call<T>(fn: () => Promise<T>): Promise<T | undefined> {
    if (pending) return undefined;
    setPending(true);
    setError("");
    try {
      return await fn();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      return undefined;
    } finally {
      setPending(false);
    }
  }

  // Fill the editor with starter code for the chosen language.
  useEffect(() => {
    if (!ps.code && coding.stage === "solve") update((s) => withProblem(s, i, (p) => ({ ...p, code: starter(p.language) })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [i, ps.code, coding.stage, update]);

  // The interviewer opens each problem by asking for the approach.
  useEffect(() => {
    const key = `solve-${i}`;
    if (coding.stage === "solve" && ps.chat.length === 0 && asked.current !== key) {
      asked.current = key;
      say(APPROACH_QUESTION, (text) =>
        update((s) => withProblem(s, i, (p) => ({ ...p, chat: [...p.chat, { id: newId(), speaker: "ai", text }] }))),
      );
    }
  }, [coding.stage, i, ps.chat.length, say, update]);

  // Time's up: the server closes the round with whatever was submitted.
  useEffect(() => {
    if (msLeft === 0 && coding.stage !== "result" && startedAt && !closing.current) {
      closing.current = true;
      void call(() => advance({ finishRound: true, followupsAnswered: ps.followupsAnswered }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [msLeft, coding.stage, startedAt]);

  async function endInterview() {
    const s = await call(() => advance({ endInterview: true, followupsAnswered: ps.followupsAnswered }));
    if (s) router.push(roundPath(server.id, "scorecard"));
  }

  function sendSolveMessage(text: string) {
    const aiTurns = ps.chat.filter((m) => m.speaker === "ai").length;
    update((s) =>
      withProblem(s, i, (p) => ({ ...p, approachGiven: true, chat: [...p.chat, { id: newId(), speaker: "user", text }] })),
    );
    const line = SOLVE_LINES[aiTurns - 1] ?? SOLVE_LAST;
    say(line, (t) => update((s) => withProblem(s, i, (p) => ({ ...p, chat: [...p.chat, { id: newId(), speaker: "ai", text: t }] }))));
  }

  async function takeHint() {
    if (sp.hintsUsed >= MAX_HINTS || busy) return;
    const r = await call(() => api.hint(server.id, i));
    if (!r) return;
    const problems = coding.problems.map((p, k) => (k === i ? { ...p, hintsUsed: r.hintsUsed, hints: [...p.hints, r.hint] } : p));
    setServer({ ...server, coding: { ...coding, problems } });
    say(`Hint ${r.hintsUsed}: ${r.hint}`, (t) =>
      update((s) => withProblem(s, i, (p) => ({ ...p, chat: [...p.chat, { id: newId(), speaker: "ai", text: t }] }))),
    );
  }

  function changeLanguage(lang: Language) {
    update((s) =>
      withProblem(s, i, (p) => ({
        ...p,
        language: lang,
        // Swap the starter code only if the student hasn't written anything yet.
        code: p.code === starter(p.language) ? starter(lang) : p.code,
      })),
    );
  }

  async function submit() {
    const review = await call(() =>
      api.submit(server.id, { problemIndex: i, language: ps.language, code: ps.code, approachGiven: ps.approachGiven }),
    );
    if (!review) return;
    setServer(await api.session(server.id));
    askFollowup(0, review.followups);
  }

  function askFollowup(idx: number, followups = sp.review?.followups ?? []) {
    if (!followups[idx]) return;
    say(followups[idx], (t) =>
      update((s) =>
        withProblem(s, i, (p) => ({ ...p, followupIndex: idx, followupChat: [...p.followupChat, { id: newId(), speaker: "ai", text: t }] })),
      ),
    );
  }

  function answerFollowup(text: string) {
    update((s) =>
      withProblem(s, i, (p) => {
        const alreadyAnswered = p.followupChat.at(-1)?.speaker === "user";
        return {
          ...p,
          followupsAnswered: alreadyAnswered ? p.followupsAnswered : p.followupsAnswered + 1,
          followupChat: [...p.followupChat, { id: newId(), speaker: "user", text }],
        };
      }),
    );
  }

  async function goNextProblem() {
    await call(() => advance({ followupsAnswered: ps.followupsAnswered }));
  }

  async function continueAfterRound() {
    const s = await call(() => advance());
    if (s) router.push(currentPath(s.id, s.status, s.currentRound));
  }

  const header = (
    <RoundHeader
      title={`Round ${n} · Coding`}
      subtitle={
        coding.stage === "result" ? "Round result" : coding.stage === "review" ? `Problem ${i + 1} review` : `Problem ${i + 1} of ${coding.problems.length}`
      }
      msLeft={msLeft}
      onEnd={endInterview}
    />
  );
  const errorLine = error && (
    <p role="alert" className="mx-auto w-full max-w-6xl px-4 pt-3 text-sm text-error">
      {error}
    </p>
  );

  if (!onRound) return <div className="p-8 text-muted">Loading…</div>;

  // ---- Round result ----
  if (coding.stage === "result" && coding.result) {
    return (
      <>
        {header}
        {errorLine}
        <main className="px-4 py-10">
          <RoundResult
            result={coding.result}
            nextLabel={next ? `${nextLabel}: ${ROUND_LABEL[next]}` : nextLabel}
            onContinue={continueAfterRound}
            onContinuePractice={continueAfterRound}
            feedbackHref={roundPath(server.id, "scorecard")}
            busy={pending}
            hasNext={next !== null}
          />
        </main>
      </>
    );
  }

  // ---- Review and follow-ups ----
  if (coding.stage === "review" && sp.review) {
    const review = sp.review;
    const explanation = explanationEstimate(ps.approachGiven || Boolean(sp.explanation), ps.followupsAnswered);
    const codeOnly = review.correctness.score + review.efficiency.score + review.edgeCases.score + review.codeQuality.score;
    const score = Math.max(0, Math.min(100, codeOnly + explanation - hintPenalty(sp.hintsUsed)));
    const lastIsAi = ps.followupChat.at(-1)?.speaker === "ai";
    const total = Math.min(FOLLOWUPS_PER_PROBLEM, review.followups.length);
    const moreQuestions = ps.followupIndex + 1 < total;
    return (
      <>
        {header}
        {errorLine}
        <main className="mx-auto grid w-full max-w-6xl flex-1 gap-4 px-4 py-6 lg:grid-cols-2">
          <Card className="space-y-3 self-start">
            <div className="flex items-baseline justify-between">
              <h2 className="font-semibold">Interviewer&apos;s read of your code</h2>
              <p className="font-heading text-lg font-bold">Score {score}</p>
            </div>
            {review.placeholder && (
              <p className="rounded-xl bg-warning-soft px-3 py-2 text-sm text-warning">
                Placeholder review. The AI judge that traces your code on tricky inputs arrives in Phase 4.
              </p>
            )}
            <RubricTable review={review} explanation={explanation} explanationPending={moreQuestions || lastIsAi} hintsUsed={sp.hintsUsed} />
            <p className="text-sm">
              Confidence: <Badge tone={review.confidence === "low" ? "warning" : "accent"}>{review.confidence}</Badge>
            </p>
            {review.confidence === "low" && <p className="text-sm text-warning">The interviewer isn&apos;t sure about correctness here.</p>}
            {review.traces.length > 0 && (
              <details className="text-sm">
                <summary className="min-h-11 cursor-pointer py-2 font-medium">
                  Traced inputs ({review.traces.filter((t) => t.match).length} of {review.traces.length} match)
                </summary>
                <ul className="space-y-1 font-mono text-xs">
                  {review.traces.map((t) => (
                    <li key={t.input} className={t.match ? "" : "text-error"}>
                      {t.match ? "✓" : "✗"} {t.input} → expected {t.expected}, yours {t.predicted}
                      {t.note && <span className="font-sans text-muted"> · {t.note}</span>}
                    </li>
                  ))}
                </ul>
              </details>
            )}
            <details className="text-sm">
              <summary className="min-h-11 cursor-pointer py-2 font-medium">Your submitted code</summary>
              <pre className="max-h-60 overflow-auto rounded-xl bg-bg p-3 font-mono text-xs">{sp.code ?? ps.code}</pre>
            </details>
          </Card>
          <div className="flex flex-col gap-4">
            <InterviewerPanel
              title="Follow-up"
              className="h-[420px]"
              messages={ps.followupChat}
              streaming={streaming}
              onSend={answerFollowup}
              mode={server.mode}
              disabled={busy || !lastIsAi}
              actions={
                <>
                  <span className="flex items-center text-sm text-muted">
                    ({Math.min(ps.followupIndex + 1, total)} of {total})
                  </span>
                  <Button variant="secondary" disabled={busy || !moreQuestions} onClick={() => askFollowup(ps.followupIndex + 1)}>
                    Next question
                  </Button>
                </>
              }
            />
            {ps.followupChat.length === 0 && !busy && (
              <Button variant="secondary" className="self-start" onClick={() => askFollowup(0)}>
                Start follow-up questions
              </Button>
            )}
            <Button onClick={goNextProblem} className="self-end" disabled={busy || pending}>
              {i === 0 ? "Go to problem 2" : "See round result"} <Icon name="arrowRight" />
            </Button>
          </div>
        </main>
      </>
    );
  }

  // ---- Solve ----
  return (
    <>
      {header}
      {errorLine}
      <MobileNotice />
      <main className="hidden min-h-0 flex-1 gap-4 p-4 lg:grid lg:h-[calc(100vh-61px)] lg:grid-cols-[minmax(320px,2fr)_3fr]">
        <Card className="overflow-y-auto">
          <ProblemPanel problem={problem} />
        </Card>
        <div className="flex min-h-0 flex-col gap-3">
          <div className="flex items-center gap-3">
            <label htmlFor="code-lang" className="sr-only">
              Language
            </label>
            <select
              id="code-lang"
              value={ps.language}
              onChange={(e) => changeLanguage(e.target.value as Language)}
              className="min-h-11 rounded-xl border border-line bg-card px-3 text-sm"
            >
              {(Object.keys(LANG_LABEL) as Language[]).map((l) => (
                <option key={l} value={l}>
                  {LANG_LABEL[l]}
                </option>
              ))}
            </select>
            <p className="text-xs text-muted">Your code is read by the interviewer, never run.</p>
            <Button className="ml-auto" onClick={submit} disabled={busy || pending}>
              {pending ? "Submitting…" : "Submit"}
            </Button>
          </div>
          <div className="min-h-0 flex-[3]">
            <CodeEditor value={ps.code} language={ps.language} onChange={(v) => update((s) => withProblem(s, i, (p) => ({ ...p, code: v })))} />
          </div>
          <InterviewerPanel
            className="min-h-[240px] flex-[2]"
            messages={ps.chat}
            streaming={streaming}
            onSend={sendSolveMessage}
            mode={server.mode}
            disabled={busy}
            actions={
              <Button variant="secondary" onClick={takeHint} disabled={busy || pending || sp.hintsUsed >= MAX_HINTS}>
                <Icon name="bulb" /> Hint {sp.hintsUsed}/{MAX_HINTS}
              </Button>
            }
          />
        </div>
      </main>
    </>
  );
}
