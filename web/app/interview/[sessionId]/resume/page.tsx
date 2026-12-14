"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { useSession } from "@/components/interview/SessionProvider";
import { RoundHeader } from "@/components/interview/RoundHeader";
import { InterviewerPanel } from "@/components/interview/InterviewerPanel";
import { ResumeView } from "@/components/interview/ResumeView";
import { LadderBar } from "@/components/interview/LadderBar";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useCountdown, useScriptedReply } from "@/lib/interview/hooks";
import { roundNumber, roundPath } from "@/lib/interview/flow";
import { newId, type SessionState } from "@/lib/interview/session";
import { MOCK_CLAIMS, MOCK_RESUME } from "@/lib/mock/resume";
import { ROUND_MINUTES } from "@/lib/mock/dashboard";
import { LADDER_STEPS } from "@/lib/types";

type R = SessionState["resume"];

const PROBE = "Can you be more specific? Give me a concrete example.";
const VAGUE_MAX_WORDS = 5;

export default function ResumePage() {
  const router = useRouter();
  const { session, update } = useSession();
  const { config, resume: r } = session;
  const claim = MOCK_CLAIMS[Math.min(r.claimIndex, MOCK_CLAIMS.length - 1)];
  const { streaming, say, busy } = useScriptedReply();
  const opened = useRef(false);
  const msLeft = useCountdown(session.roundStartedAt.resume, ROUND_MINUTES.resume, r.finished);
  const n = roundNumber(config.rounds, "resume");

  const setR = (fn: (r: R) => R) => update((s) => ({ ...s, resume: fn(s.resume) }));
  const aiSays = (text: string) =>
    say(text, (t) => setR((cur) => ({ ...cur, chat: [...cur.chat, { id: newId(), speaker: "ai", text: t }] })));

  useEffect(() => {
    if (!session.roundStartedAt.resume) {
      update((s) => ({ ...s, roundStartedAt: { ...s.roundStartedAt, resume: Date.now() } }));
    }
  }, [session.roundStartedAt.resume, update]);

  useEffect(() => {
    if (r.chat.length === 0 && !opened.current) {
      opened.current = true;
      aiSays(MOCK_CLAIMS[0].questions[0]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r.chat.length]);

  useEffect(() => {
    if (msLeft === 0 && !r.finished && session.roundStartedAt.resume) {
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
    if (nextClaim < MOCK_CLAIMS.length) {
      setR((cur) => ({ ...cur, claimIndex: nextClaim, step: 0 }));
      aiSays(`Let's talk about something else. ${MOCK_CLAIMS[nextClaim].questions[0]}`);
    } else {
      setR((cur) => ({ ...cur, finished: true }));
      aiSays("That's all I wanted to ask. Thank you, that's the end of the interview.");
    }
  }

  return (
    <>
      <RoundHeader
        title={`Round ${n} · Resume`}
        msLeft={msLeft}
        onEnd={() => router.push(roundPath(config.id, "scorecard"))}
        right={session.practiceMode ? <Badge tone="warning">Practice mode</Badge> : undefined}
      />
      <main className="mx-auto grid w-full max-w-6xl flex-1 gap-4 px-4 py-6 md:grid-cols-[2fr_3fr]">
        <Card className="order-2 md:order-1">
          <ResumeView resume={MOCK_RESUME} activeProjectId={r.finished ? null : claim.projectId} />
          {config.resumeFileName && config.resumeFileName !== MOCK_RESUME.fileName && (
            <p className="mt-4 text-xs text-muted">
              You uploaded {config.resumeFileName}. Parsing arrives in Phase 5, so this round uses a sample resume.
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
            mode={config.mode}
            disabled={busy || r.finished}
          />
          {r.finished && (
            <Button className="self-end" disabled={busy} onClick={() => router.push(roundPath(config.id, "scorecard"))}>
              See your scorecard <Icon name="arrowRight" />
            </Button>
          )}
        </div>
      </main>
    </>
  );
}
