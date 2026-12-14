"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef } from "react";
import { useSession } from "@/components/interview/SessionProvider";
import { RoundHeader } from "@/components/interview/RoundHeader";
import { InterviewerPanel } from "@/components/interview/InterviewerPanel";
import { DepthMeter } from "@/components/interview/DepthMeter";
import { TopicTabs } from "@/components/interview/TopicTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useCountdown, useScriptedReply } from "@/lib/interview/hooks";
import { nextRound, pathAfter, roundNumber, roundPath, ROUND_LABEL } from "@/lib/interview/flow";
import { newId, type SessionState } from "@/lib/interview/session";
import { GOOD_ANSWER_MIN_WORDS, isGoodAnswer } from "@/lib/interview/fundamentals";
import { topicsForRole } from "@/lib/mock/fundamentals";
import { ROLES, ROUND_MINUTES } from "@/lib/mock/dashboard";

type F = SessionState["fundamentals"];

export default function FundamentalsPage() {
  const router = useRouter();
  const { session, update } = useSession();
  const { config, fundamentals: f } = session;
  const topics = useMemo(() => topicsForRole(config.role), [config.role]);
  const topic = topics[Math.min(f.subjectIndex, topics.length - 1)];
  const { streaming, say, busy } = useScriptedReply();
  const opened = useRef(false);
  const msLeft = useCountdown(session.roundStartedAt.fundamentals, ROUND_MINUTES.fundamentals, f.finished);
  const n = roundNumber(config.rounds, "fundamentals");
  const next = nextRound(config.rounds, "fundamentals");
  const roleLabel = ROLES.find((r) => r.id === config.role)?.label ?? config.role;

  const setF = (fn: (f: F) => F) => update((s) => ({ ...s, fundamentals: fn(s.fundamentals) }));
  const aiSays = (text: string, then?: (f: F) => F) =>
    say(text, (t) => setF((cur) => ({ ...(then ? then(cur) : cur), chat: [...cur.chat, { id: newId(), speaker: "ai", text: t }] })));

  useEffect(() => {
    if (!session.roundStartedAt.fundamentals) {
      update((s) => ({ ...s, roundStartedAt: { ...s.roundStartedAt, fundamentals: Date.now() } }));
    }
  }, [session.roundStartedAt.fundamentals, update]);

  useEffect(() => {
    if (f.chat.length === 0 && !opened.current) {
      opened.current = true;
      say(`Let's start with ${topics[0].subject}. ${topics[0].levels[0].question}`, (t) =>
        setF((cur) => ({ ...cur, chat: [...cur.chat, { id: newId(), speaker: "ai", text: t }] })),
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [f.chat.length]);

  useEffect(() => {
    if (msLeft === 0 && !f.finished && session.roundStartedAt.fundamentals) moveOn(f.level, false, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [msLeft]);

  /** Record the current topic and move to the next subject (or end the round). */
  function moveOn(depthReached: number, skipped: boolean, timeUp = false) {
    const result = { subject: topic.subject, topic: topic.topic, depthReached, skipped };
    const nextIdx = f.subjectIndex + 1;
    if (timeUp || nextIdx >= topics.length) {
      setF((cur) => ({ ...cur, results: [...cur.results, result], finished: true }));
      aiSays(timeUp ? "That's time for this round. Thank you." : "That's all for this round. Thank you.");
      return;
    }
    setF((cur) => ({ ...cur, results: [...cur.results, result], subjectIndex: nextIdx, level: 0, nudged: false }));
    aiSays(`Let's move to ${topics[nextIdx].subject}. ${topics[nextIdx].levels[0].question}`);
  }

  function onAnswer(text: string) {
    setF((cur) => ({ ...cur, chat: [...cur.chat, { id: newId(), speaker: "user", text }] }));
    if (isGoodAnswer(text)) {
      if (f.level < 3) {
        const lvl = f.level + 1;
        setF((cur) => ({ ...cur, level: lvl, nudged: false }));
        aiSays(`${topic.levels[f.level].goodReply} ${topic.levels[lvl].question}`);
      } else {
        moveOn(4, false);
      }
    } else if (!f.nudged) {
      setF((cur) => ({ ...cur, nudged: true }));
      aiSays(topic.levels[f.level].nudge);
    } else {
      moveOn(f.level, false);
    }
  }

  const done = topics.map((_, i) => i < f.subjectIndex || (f.finished && i === f.subjectIndex));

  return (
    <>
      <RoundHeader
        title={`Round ${n} · Fundamentals`}
        subtitle={roleLabel}
        msLeft={msLeft}
        onEnd={() => router.push(roundPath(config.id, "scorecard"))}
        right={session.practiceMode ? <Badge tone="warning">Practice mode</Badge> : undefined}
      />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-4 px-4 py-6">
        <TopicTabs subjects={topics.map((t) => t.subject)} current={f.finished ? -1 : f.subjectIndex} done={done} />
        {!f.finished && (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm">
              Current: <span className="font-semibold">{topic.subject} · {topic.topic}</span>
            </p>
            <DepthMeter level={f.level + 1} />
          </div>
        )}
        <InterviewerPanel
          className="h-[55vh] min-h-[360px]"
          messages={f.chat}
          streaming={streaming}
          onSend={onAnswer}
          mode={config.mode}
          disabled={busy || f.finished}
          actions={
            !f.finished && (
              <Button variant="secondary" disabled={busy} onClick={() => moveOn(f.level, true)}>
                <Icon name="skip" /> Skip topic
              </Button>
            )
          }
        />
        <p className="text-xs text-muted">
          Phase 1 uses a fake judge: answers of {GOOD_ANSWER_MIN_WORDS}+ words count as good and go one level deeper.
        </p>
        {f.finished && (
          <Button className="self-end" disabled={busy} onClick={() => router.push(pathAfter(config.id, config.rounds, "fundamentals"))}>
            {next ? `Continue to Round ${n + 1}: ${ROUND_LABEL[next]}` : "See your scorecard"} <Icon name="arrowRight" />
          </Button>
        )}
      </main>
    </>
  );
}
