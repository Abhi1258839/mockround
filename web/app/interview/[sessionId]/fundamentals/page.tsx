"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useRoundGuard, useSession } from "@/components/interview/SessionProvider";
import { RoundHeader } from "@/components/interview/RoundHeader";
import { InterviewerPanel } from "@/components/interview/InterviewerPanel";
import { DepthMeter } from "@/components/interview/DepthMeter";
import { TopicTabs } from "@/components/interview/TopicTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useCountdown } from "@/lib/interview/hooks";
import { useTalk } from "@/lib/interview/useTalk";
import { currentPath, nextRound, roundNumber, roundPath, ROUND_LABEL, ROUND_MINUTES, toMillis } from "@/lib/interview/flow";
import { ApiError } from "@/lib/api";

export default function FundamentalsPage() {
  const router = useRouter();
  const { server, setServer, advance } = useSession();
  const onRound = useRoundGuard("fundamentals");
  const f = server.fundamentals;
  const { send, thinking, pendingLine, error } = useTalk(server.id, setServer);
  const opened = useRef(false);
  const [pending, setPending] = useState(false);
  const [moveError, setMoveError] = useState("");
  const startedAt = toMillis(f?.startedAt);
  const finished = f?.finished ?? false;
  const msLeft = useCountdown(startedAt, ROUND_MINUTES.fundamentals, finished);
  const n = roundNumber(server.rounds, "fundamentals");
  const next = nextRound(server.rounds, "fundamentals");

  // Open the round: the server picks the first topic and writes a fresh question.
  useEffect(() => {
    if (onRound && f && f.chat.length === 0 && !opened.current) {
      opened.current = true;
      void send("start");
    }
  }, [onRound, f, send]);

  useEffect(() => {
    if (msLeft === 0 && startedAt && !finished) void send("end");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [msLeft]);

  /** The server scores the round from the judged answers and moves the interview on. */
  async function finishRound(end = false) {
    if (pending) return;
    setPending(true);
    setMoveError("");
    try {
      const s = await advance(end ? { endInterview: true } : {});
      router.push(end ? roundPath(s.id, "scorecard") : currentPath(s.id, s.status, s.currentRound));
    } catch (e) {
      setMoveError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setPending(false);
    }
  }

  if (!onRound || !f) return <div className="p-8 text-muted">Loading…</div>;

  const topic = f.topics[Math.min(f.current, f.topics.length - 1)];
  const messages = pendingLine ? [...f.chat, pendingLine] : f.chat;

  return (
    <>
      <RoundHeader
        title={`Round ${n} · Fundamentals`}
        subtitle={server.roleLabel}
        msLeft={msLeft}
        onEnd={() => finishRound(true)}
        right={server.practiceMode ? <Badge tone="warning">Practice mode</Badge> : undefined}
      />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-4 px-4 py-6">
        <TopicTabs
          subjects={f.topics.map((t) => t.subject)}
          current={finished ? -1 : f.current}
          done={f.topics.map((t) => t.status === "done")}
        />
        {!finished && topic && (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm">
              Current: <span className="font-semibold">{topic.subject} · {topic.topic}</span>
            </p>
            <DepthMeter level={f.level} />
          </div>
        )}
        <InterviewerPanel
          className="h-[55vh] min-h-[360px]"
          messages={messages}
          streaming={thinking ? "" : null}
          onSend={(text) => void send("answer", text)}
          mode={server.mode}
          disabled={thinking || finished || f.chat.length === 0}
          actions={
            !finished && (
              <Button variant="secondary" disabled={thinking || f.chat.length === 0} onClick={() => void send("skip")}>
                <Icon name="skip" /> Skip topic
              </Button>
            )
          }
        />
        {!f.aiJudged && (
          <p className="text-xs text-muted">The AI judge isn&apos;t configured on the server, so answers are scored by length for now.</p>
        )}
        {(error || moveError) && (
          <p role="alert" className="text-sm text-error">
            {error || moveError}
          </p>
        )}
        {finished && (
          <Button className="self-end" disabled={pending} onClick={() => finishRound()}>
            {next ? `Continue to Round ${n + 1}: ${ROUND_LABEL[next]}` : "See your scorecard"} <Icon name="arrowRight" />
          </Button>
        )}
      </main>
    </>
  );
}
