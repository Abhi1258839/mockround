"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useRoundGuard, useSession } from "@/components/interview/SessionProvider";
import { RoundHeader } from "@/components/interview/RoundHeader";
import { InterviewerPanel } from "@/components/interview/InterviewerPanel";
import { ResumeView } from "@/components/interview/ResumeView";
import { LadderBar } from "@/components/interview/LadderBar";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useCountdown, useScriptedReply } from "@/lib/interview/hooks";
import { currentPath, roundNumber, roundPath, ROUND_MINUTES, toMillis } from "@/lib/interview/flow";
import { newId, type LocalState } from "@/lib/interview/session";
import { ApiError } from "@/lib/api";
import { LADDER_STEPS } from "@/lib/types";

type R = LocalState["resume"];

const PROBE = "Can you be more specific? Give me a concrete example.";
const VAGUE_MAX_WORDS = 5;

export default function ResumePage() {
  const router = useRouter();
  const { server, local, update, advance } = useSession();
  const onRound = useRoundGuard("resume");
  const r = local.resume;
  const round = server.resume;
  const claims = round?.claims ?? [];
  const claim = claims[Math.min(r.claimIndex, claims.length - 1)];
  const { streaming, say, busy } = useScriptedReply();
  const opened = useRef(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const startedAt = toMillis(round?.startedAt);
  const msLeft = useCountdown(startedAt, ROUND_MINUTES.resume, r.finished);
  const n = roundNumber(server.rounds, "resume");

  async function finishRound(end = false) {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      const s = await advance({ resumeAnswered: r.answered, ...(end ? { endInterview: true } : {}) });
      router.push(end ? roundPath(s.id, "scorecard") : currentPath(s.id, s.status, s.currentRound));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setPending(false);
    }
  }

  const setR = (fn: (r: R) => R) => update((s) => ({ ...s, resume: fn(s.resume) }));
  const aiSays = (text: string) =>
    say(text, (t) => setR((cur) => ({ ...cur, chat: [...cur.chat, { id: newId(), speaker: "ai", text: t }] })));

  useEffect(() => {
    if (onRound && claims.length && r.chat.length === 0 && !opened.current) {
      opened.current = true;
      aiSays(claims[0].questions[0]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r.chat.length]);

  useEffect(() => {
    if (msLeft === 0 && !r.finished && startedAt) {
      setR((cur) => ({ ...cur, finished: true }));
      aiSays("That's time. Thank you, that's the end of the interview.");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [msLeft]);

  function onAnswer(text: string) {
    const words = text.trim().split(/\s+/).length;
    const lastAi = [...r.chat].reverse().find((m) => m.speaker === "ai")?.text;
    setR((cur) => ({ ...cur, answered: cur.answered + 1, chat: [...cur.chat, { id: newId(), speaker: "user", text }] }));

    // Go deeper once on a vague answer (Phase 1 stand-in for the interviewer's judgment).
    if (words <= VAGUE_MAX_WORDS && lastAi !== PROBE) {
      aiSays(PROBE);
      return;
    }
    if (r.step < LADDER_STEPS.length - 1) {
      const step = r.step + 1;
      setR((cur) => ({ ...cur, step }));
      aiSays(claim.questions[step]);
      return;
    }
    const nextClaim = r.claimIndex + 1;
    if (nextClaim < claims.length) {
      setR((cur) => ({ ...cur, claimIndex: nextClaim, step: 0 }));
      aiSays(`Let's talk about something else. ${claims[nextClaim].questions[0]}`);
    } else {
      setR((cur) => ({ ...cur, finished: true }));
      aiSays("That's all I wanted to ask. Thank you, that's the end of the interview.");
    }
  }

  if (!onRound || !round || !claim) return <div className="p-8 text-muted">Loading…</div>;

  return (
    <>
      <RoundHeader
        title={`Round ${n} · Resume`}
        msLeft={msLeft}
        onEnd={() => finishRound(true)}
        right={server.practiceMode ? <Badge tone="warning">Practice mode</Badge> : undefined}
      />
      <main className="mx-auto grid w-full max-w-6xl flex-1 gap-4 px-4 py-6 md:grid-cols-[2fr_3fr]">
        <Card className="order-2 md:order-1">
          <ResumeView resume={round.resume} activeProjectId={r.finished ? null : claim.projectId} />
          {round.isSample && (
            <p className="mt-4 text-xs text-muted">
              Reading your own resume arrives in Phase 5, so this round uses a sample resume.
            </p>
          )}
        </Card>
        <div className="order-1 flex flex-col gap-3 md:order-2">
          <LadderBar step={r.finished ? LADDER_STEPS.length : r.step} />
          <InterviewerPanel
            className="h-[55vh] min-h-[360px]"
            messages={r.chat}
            streaming={streaming}
            onSend={onAnswer}
            mode={server.mode}
            disabled={busy || r.finished}
          />
          {error && (
            <p role="alert" className="text-sm text-error">
              {error}
            </p>
          )}
          {r.finished && (
            <Button className="self-end" disabled={busy || pending} onClick={() => finishRound()}>
              See your scorecard <Icon name="arrowRight" />
            </Button>
          )}
        </div>
      </main>
    </>
  );
}
