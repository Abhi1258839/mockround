"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { useSession } from "@/components/interview/SessionProvider";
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
import { useCountdown, useScriptedReply } from "@/lib/interview/hooks";
import { nextRound, pathAfter, roundNumber, roundPath, ROUND_LABEL } from "@/lib/interview/flow";
import { newId, type CodingProblemState, type SessionState } from "@/lib/interview/session";
import { codingRoundResult, problemScoreFor, explanationFor } from "@/lib/interview/coding";
import { FOLLOWUPS_PER_PROBLEM, MAX_HINTS } from "@/lib/interview/scoring";
import { MOCK_PROBLEMS, MOCK_REVIEWS } from "@/lib/mock/problems";
import { CUTOFFS, ROUND_MINUTES } from "@/lib/mock/dashboard";
import type { Language } from "@/lib/types";

const LANG_LABEL: Record<Language, string> = { cpp: "C++", java: "Java", python: "Python", javascript: "JavaScript" };

function withProblem(s: SessionState, i: 0 | 1, fn: (p: CodingProblemState) => CodingProblemState): SessionState {
  const problems = [...s.coding.problems] as SessionState["coding"]["problems"];
  problems[i] = fn(problems[i]);
  return { ...s, coding: { ...s.coding, problems } };
}

export default function CodingPage() {
  const router = useRouter();
  const { session, update } = useSession();
  const { config, coding } = session;
  const i = coding.current;
  const problem = MOCK_PROBLEMS[i];
  const review = MOCK_REVIEWS[i];
  const ps = coding.problems[i];
  const { streaming, say, busy } = useScriptedReply();
  const asked = useRef<string | null>(null);

  const msLeft = useCountdown(session.roundStartedAt.coding, ROUND_MINUTES.coding, coding.stage === "result");
  const n = roundNumber(config.rounds, "coding");
  const next = nextRound(config.rounds, "coding");
  const nextLabel = next ? `Continue to Round ${n + 1}` : "See your scorecard";

  // Start the round clock the first time this screen opens.
  useEffect(() => {
    if (!session.roundStartedAt.coding) {
      update((s) => ({ ...s, roundStartedAt: { ...s.roundStartedAt, coding: Date.now() } }));
    }
  }, [session.roundStartedAt.coding, update]);

  // Fill the editor with starter code for the chosen language.
  useEffect(() => {
    if (!ps.code) update((s) => withProblem(s, i, (p) => ({ ...p, code: problem.starterCode[p.language] })));
  }, [i, ps.code, problem, update]);

  // The interviewer opens each problem by asking for the approach.
  useEffect(() => {
    const key = `solve-${i}`;
    if (coding.stage === "solve" && ps.chat.length === 0 && asked.current !== key) {
      asked.current = key;
      say(problem.approachQuestion, (text) =>
        update((s) => withProblem(s, i, (p) => ({ ...p, chat: [...p.chat, { id: newId(), speaker: "ai", text }] }))),
      );
    }
  }, [coding.stage, i, ps.chat.length, problem, say, update]);

  // Time's up: close the round with whatever was submitted.
  useEffect(() => {
    if (msLeft === 0 && coding.stage !== "result" && session.roundStartedAt.coding) {
      update((s) => ({ ...s, coding: { ...s.coding, stage: "result" } }));
    }
  }, [msLeft, coding.stage, session.roundStartedAt.coding, update]);

  function endInterview() {
    router.push(roundPath(config.id, "scorecard"));
  }

  function sendSolveMessage(text: string) {
    const aiTurns = ps.chat.filter((m) => m.speaker === "ai").length;
    update((s) =>
      withProblem(s, i, (p) => ({
        ...p,
        approachGiven: true,
        chat: [...p.chat, { id: newId(), speaker: "user", text }],
      })),
    );
    const line = problem.interviewerLines[aiTurns - 1] ?? "Okay. Tell me when you're ready to submit.";
    say(line, (t) => update((s) => withProblem(s, i, (p) => ({ ...p, chat: [...p.chat, { id: newId(), speaker: "ai", text: t }] }))));
  }

  function takeHint() {
    if (ps.hintsUsed >= MAX_HINTS || busy) return;
    const h = ps.hintsUsed;
    update((s) => withProblem(s, i, (p) => ({ ...p, hintsUsed: p.hintsUsed + 1 })));
    say(`Hint ${h + 1}: ${problem.hints[h]}`, (t) =>
      update((s) => withProblem(s, i, (p) => ({ ...p, chat: [...p.chat, { id: newId(), speaker: "ai", text: t }] }))),
    );
  }

  function changeLanguage(lang: Language) {
    update((s) =>
      withProblem(s, i, (p) => ({
        ...p,
        language: lang,
        // Swap the starter code only if the student hasn't written anything yet.
        code: p.code === problem.starterCode[p.language] ? problem.starterCode[lang] : p.code,
      })),
    );
  }

  function submit() {
    update((s) => {
      const next = withProblem(s, i, (p) => ({ ...p, submitted: true }));
      return { ...next, coding: { ...next.coding, stage: "review" } };
    });
    askFollowup(0);
  }

  function askFollowup(idx: number) {
    say(review.followups[idx], (t) =>
      update((s) =>
        withProblem(s, i, (p) => ({
          ...p,
          followupIndex: idx,
          followupChat: [...p.followupChat, { id: newId(), speaker: "ai", text: t }],
        })),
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

  function goNextProblem() {
    if (i === 0) {
      update((s) => ({ ...s, coding: { ...s.coding, current: 1, stage: "solve" } }));
    } else {
      update((s) => ({ ...s, coding: { ...s.coding, stage: "result" } }));
    }
  }

  function continueAfterRound(practice: boolean) {
    update((s) => ({ ...s, practiceMode: s.practiceMode || practice }));
    router.push(pathAfter(config.id, config.rounds, "coding"));
  }

  const header = (
    <RoundHeader
      title={`Round ${n} · Coding`}
      subtitle={
        coding.stage === "result" ? "Round result" : coding.stage === "review" ? `Problem ${i + 1} review` : `Problem ${i + 1} of 2`
      }
      msLeft={msLeft}
      onEnd={endInterview}
    />
  );

  // ---- Round result ----
  if (coding.stage === "result") {
    const result = codingRoundResult(session, CUTOFFS[config.difficulty]);
    return (
      <>
        {header}
        <main className="px-4 py-10">
          <RoundResult
            result={result}
            nextLabel={next ? `${nextLabel}: ${ROUND_LABEL[next]}` : nextLabel}
            onContinue={() => continueAfterRound(false)}
            onContinuePractice={() => continueAfterRound(true)}
            feedbackHref={roundPath(config.id, "scorecard")}
          />
        </main>
      </>
    );
  }

  // ---- Review and follow-ups ----
  if (coding.stage === "review") {
    const explanation = explanationFor(ps);
    const score = problemScoreFor(ps, review);
    const lastIsAi = ps.followupChat.at(-1)?.speaker === "ai";
    const moreQuestions = ps.followupIndex + 1 < FOLLOWUPS_PER_PROBLEM;
    return (
      <>
        {header}
        <main className="mx-auto grid w-full max-w-6xl flex-1 gap-4 px-4 py-6 lg:grid-cols-2">
          <Card className="space-y-3 self-start">
            <div className="flex items-baseline justify-between">
              <h2 className="font-semibold">Interviewer&apos;s read of your code</h2>
              <p className="font-heading text-lg font-bold">Score {score}</p>
            </div>
            <RubricTable review={review} explanation={explanation} explanationPending={moreQuestions || lastIsAi} hintsUsed={ps.hintsUsed} />
            <p className="text-sm">
              Confidence: <Badge tone={review.confidence === "low" ? "warning" : "accent"}>{review.confidence}</Badge>
            </p>
            {review.confidence === "low" && (
              <p className="text-sm text-warning">The interviewer isn&apos;t sure about correctness here.</p>
            )}
            <details className="text-sm">
              <summary className="min-h-11 cursor-pointer py-2 font-medium">Traced inputs ({review.traces.filter((t) => t.match).length} of {review.traces.length} match)</summary>
              <ul className="space-y-1 font-mono text-xs">
                {review.traces.map((t) => (
                  <li key={t.input} className={t.match ? "" : "text-error"}>
                    {t.match ? "✓" : "✗"} {t.input} → expected {t.expected}, yours {t.predicted}
                    {t.note && <span className="font-sans text-muted"> · {t.note}</span>}
                  </li>
                ))}
              </ul>
            </details>
            <details className="text-sm">
              <summary className="min-h-11 cursor-pointer py-2 font-medium">Your submitted code</summary>
              <pre className="max-h-60 overflow-auto rounded-xl bg-bg p-3 font-mono text-xs">{ps.code}</pre>
            </details>
          </Card>
          <div className="flex flex-col gap-4">
            <InterviewerPanel
              title="Follow-up"
              className="h-[420px]"
              messages={ps.followupChat}
              streaming={streaming}
              onSend={answerFollowup}
              mode={config.mode}
              disabled={busy || !lastIsAi}
              actions={
                <>
                  <span className="flex items-center text-sm text-muted">
                    ({Math.min(ps.followupIndex + 1, FOLLOWUPS_PER_PROBLEM)} of {FOLLOWUPS_PER_PROBLEM})
                  </span>
                  <Button variant="secondary" disabled={busy || !moreQuestions} onClick={() => askFollowup(ps.followupIndex + 1)}>
                    Next question
                  </Button>
                </>
              }
            />
            <Button onClick={goNextProblem} className="self-end" disabled={busy}>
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
            <Button className="ml-auto" onClick={submit} disabled={busy}>
              Submit
            </Button>
          </div>
          <div className="min-h-0 flex-[3]">
            <CodeEditor
              value={ps.code}
              language={ps.language}
              onChange={(v) => update((s) => withProblem(s, i, (p) => ({ ...p, code: v })))}
            />
          </div>
          <InterviewerPanel
            className="min-h-[240px] flex-[2]"
            messages={ps.chat}
            streaming={streaming}
            onSend={sendSolveMessage}
            mode={config.mode}
            disabled={busy}
            actions={
              <Button variant="secondary" onClick={takeHint} disabled={busy || ps.hintsUsed >= MAX_HINTS}>
                <Icon name="bulb" /> Hint {ps.hintsUsed}/{MAX_HINTS}
              </Button>
            }
          />
        </div>
      </main>
    </>
  );
}
