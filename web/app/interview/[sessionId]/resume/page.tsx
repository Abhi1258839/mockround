"use client";

import Link from "next/link";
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
import { useCountdown } from "@/lib/interview/hooks";
import { useTalk } from "@/lib/interview/useTalk";
import { currentPath, roundNumber, roundPath, ROUND_MINUTES, toMillis } from "@/lib/interview/flow";
import { ApiError } from "@/lib/api";
import { LADDER_STEPS } from "@/lib/types";

export default function ResumePage() {
  const router = useRouter();
  const { server, setServer, advance } = useSession();
  const onRound = useRoundGuard("resume");
  const round = server.resume;
  const { send, thinking, pendingLine, error } = useTalk(server.id, setServer);
  const opened = useRef(false);
  const [pending, setPending] = useState(false);
  const [moveError, setMoveError] = useState("");
  const startedAt = toMillis(round?.startedAt);
  const finished = round?.finished ?? false;
  const msLeft = useCountdown(startedAt, ROUND_MINUTES.resume, finished);
  const n = roundNumber(server.rounds, "resume");

  useEffect(() => {
    if (onRound && round && round.chat.length === 0 && round.claims.length > 0 && !opened.current) {
      opened.current = true;
      void send("start");
    }
  }, [onRound, round, send]);

  useEffect(() => {
    if (msLeft === 0 && startedAt && !finished) void send("end");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [msLeft]);

  async function finishRound(end = false) {
    if (pending) return;
    setPending(true);
    setMoveError("");
    try {
      // The server waits for the last claim to be judged, so this can take a few seconds.
      const s = await advance(end ? { endInterview: true } : {});
      router.push(end ? roundPath(s.id, "scorecard") : currentPath(s.id, s.status, s.currentRound));
    } catch (e) {
      setMoveError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setPending(false);
    }
  }

  if (!onRound || !round) return <div className="p-8 text-muted">Loading…</div>;

  const claim = round.claims[Math.min(round.current, round.claims.length - 1)];
  const messages = pendingLine ? [...round.chat, pendingLine] : round.chat;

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
          <ResumeView resume={round.resume} activeProjectId={finished || !claim ? null : claim.id} />
          {round.isSample && (
            <p className="mt-4 text-xs text-muted">
              We couldn&apos;t read projects from your resume, so this round uses a sample resume.{" "}
              <Link href="/resume" className="text-accent underline">
                Check your resume
              </Link>{" "}
              before your next interview.
            </p>
          )}
        </Card>
        <div className="order-1 flex flex-col gap-3 md:order-2">
          {claim && !finished && (
            <p className="text-sm">
              Claim {round.current + 1} of {round.claims.length}: <span className="font-semibold">{claim.name}</span>
            </p>
          )}
          <LadderBar step={finished ? LADDER_STEPS.length : round.step} />
          <InterviewerPanel
            className="h-[55vh] min-h-[360px]"
            messages={messages}
            streaming={thinking ? "" : null}
            onSend={(text) => void send("answer", text)}
            mode={server.mode}
            disabled={thinking || finished || round.chat.length === 0}
          />
          {(error || moveError) && (
            <p role="alert" className="text-sm text-error">
              {error || moveError}
            </p>
          )}
          {finished && (
            <Button className="self-end" disabled={pending} onClick={() => finishRound()}>
              {pending ? "Scoring your answers…" : "See your scorecard"} <Icon name="arrowRight" />
            </Button>
          )}
        </div>
      </main>
    </>
  );
}
