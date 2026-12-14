"use client";

import Link from "next/link";
import { useMemo } from "react";
import { useSession } from "@/components/interview/SessionProvider";
import { Card } from "@/components/ui/Card";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { codingRoundResult } from "@/lib/interview/coding";
import { fundamentalsResultsSoFar } from "@/lib/interview/fundamentals";
import { fundamentalsScore, overallScore, resumeScore, verdict } from "@/lib/interview/scoring";
import { orderedRounds, ROUND_LABEL } from "@/lib/interview/flow";
import { topicsForRole } from "@/lib/mock/fundamentals";
import { CUTOFFS, MOCK_SCORECARD_TEXT, ROLES } from "@/lib/mock/dashboard";
import type { RoundKind } from "@/lib/types";

export default function ScorecardPage() {
  const { session } = useSession();
  const { config } = session;
  const roleLabel = ROLES.find((r) => r.id === config.role)?.label ?? config.role;

  const { perRound, coding } = useMemo(() => {
    const per: Partial<Record<RoundKind, number>> = {};
    const taken = orderedRounds(config.rounds);
    const codingRes = codingRoundResult(session, CUTOFFS[config.difficulty]);
    if (taken.includes("coding") && session.roundStartedAt.coding) per.coding = Math.round(codingRes.average);
    if (taken.includes("fundamentals") && session.roundStartedAt.fundamentals) {
      per.fundamentals = fundamentalsScore(fundamentalsResultsSoFar(session, topicsForRole(config.role)));
    }
    if (taken.includes("resume") && session.roundStartedAt.resume) per.resume = resumeScore(session.resume.answered);
    return { perRound: per, coding: codingRes };
  }, [session, config]);

  const overall = overallScore(perRound);
  const anyTaken = Object.keys(perRound).length > 0;
  const date = new Date(session.startedAt).toLocaleDateString("en-GB", { day: "2-digit", month: "short" });

  return (
    <div className="min-h-full">
      <header className="border-b border-line bg-card">
        <div className="mx-auto grid max-w-4xl grid-cols-[auto_1fr_auto] items-center px-4 py-2">
          <Link href="/home" className="flex min-h-11 items-center gap-1 text-sm text-muted hover:text-ink">
            <Icon name="arrowLeft" size={16} /> Home
          </Link>
          <h1 className="text-center font-semibold">Interview scorecard · {date}</h1>
          <span className="w-14" />
        </div>
      </header>

      <main className="mx-auto max-w-4xl space-y-5 px-4 py-6">
        <Card className="flex flex-wrap items-baseline gap-x-8 gap-y-2">
          <p className="font-heading text-3xl font-bold">
            Overall {anyTaken ? overall : "–"} <span className="text-lg font-normal text-muted">/ 100</span>
          </p>
          <p className="text-sm">
            <span className="text-muted">Verdict:</span>{" "}
            {anyTaken ? verdict(overall, roleLabel, config.difficulty === "top" ? "top product company" : "standard") : "No rounds completed"}
          </p>
          {session.practiceMode && <Badge tone="warning">Rounds after coding taken in practice mode</Badge>}
        </Card>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {(["coding", "fundamentals", "resume"] as RoundKind[]).map((k) => (
            <Card key={k} className="p-4">
              <div className="flex items-baseline justify-between">
                <h2 className="font-semibold">{ROUND_LABEL[k]}</h2>
                <p className="font-heading text-2xl font-bold">{perRound[k] ?? "–"}</p>
              </div>
              {k === "coding" && perRound.coding !== undefined && (
                <p className={`mt-1 flex items-center gap-1 text-sm ${coding.cleared ? "text-success" : "text-error"}`}>
                  <Icon name={coding.cleared ? "check" : "x"} size={16} /> {coding.cleared ? "cleared" : "not cleared"}
                </p>
              )}
              {perRound[k] === undefined && <p className="mt-1 text-sm text-muted">Not taken</p>}
            </Card>
          ))}
        </div>

        <Card>
          <h2 className="font-semibold">What went well</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {MOCK_SCORECARD_TEXT.strengths.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </Card>

        <Card>
          <div className="flex items-baseline justify-between">
            <h2 className="font-semibold">Fix these first</h2>
            <span className="text-sm text-muted">Practise</span>
          </div>
          <ol className="mt-2 divide-y divide-line text-sm">
            {MOCK_SCORECARD_TEXT.fixes.map((f, i) => (
              <li key={f.text}>
                <Link href={f.href} className="flex min-h-11 items-center gap-3 py-2 hover:text-accent">
                  <span className="text-muted">{i + 1}.</span>
                  <span className="flex-1">{f.text}</span>
                  <Icon name="arrowRight" size={16} className="text-muted" />
                </Link>
              </li>
            ))}
          </ol>
        </Card>

        <Card>
          <h2 className="font-semibold">Moments to review</h2>
          <ul className="mt-2 space-y-1 text-sm">
            {MOCK_SCORECARD_TEXT.moments.map((m) => (
              <li key={m.time} className="flex min-h-11 items-center gap-3">
                <Icon name="play" size={16} className="text-accent" />
                <span className="font-mono">{m.time}</span>
                <span>{m.text}</span>
              </li>
            ))}
          </ul>
        </Card>

        <p className="text-xs text-muted">
          This is practice feedback, not a prediction of a real result. In Phase 1 the strengths, fixes and moments are sample text;
          round scores come from this session.
        </p>

        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" disabled title="Arrives in Phase 9">
            <Icon name="share" /> Share scorecard
          </Button>
          <LinkButton href="/practice" variant="secondary">
            <Icon name="refresh" /> Retry weak topics
          </LinkButton>
          <LinkButton href="/interview/setup">
            New interview <Icon name="arrowRight" />
          </LinkButton>
        </div>
      </main>
    </div>
  );
}
