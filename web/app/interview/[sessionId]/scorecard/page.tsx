"use client";

import Link from "next/link";
import { useSession } from "@/components/interview/SessionProvider";
import { Card } from "@/components/ui/Card";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { LoadState } from "@/components/ui/LoadState";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { currentPath, ROUND_LABEL } from "@/lib/interview/flow";
import type { RoundKind } from "@/lib/types";

export default function ScorecardPage() {
  const { server } = useSession();
  const { data: card, error, loading, reload } = useApi(() => api.scorecard(server.id));
  const date = new Date(server.startedAt).toLocaleDateString("en-GB", { day: "2-digit", month: "short" });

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
        {!card ? (
          <LoadState loading={loading} error={error} onRetry={reload} />
        ) : card.status === "pending" ? (
          <Card className="space-y-3">
            <p>Your scorecard is ready when the interview ends.</p>
            <LinkButton href={currentPath(server.id, server.status, server.currentRound)}>
              Back to the interview <Icon name="arrowRight" />
            </LinkButton>
          </Card>
        ) : (
          <>
            <Card className="flex flex-wrap items-baseline gap-x-8 gap-y-2">
              <p className="font-heading text-3xl font-bold">
                Overall {card.overall ?? "–"} <span className="text-lg font-normal text-muted">/ 100</span>
              </p>
              <p className="text-sm">
                <span className="text-muted">Verdict:</span> {card.verdict}
              </p>
              {card.practiceMode && <Badge tone="warning">Rounds after coding taken in practice mode</Badge>}
            </Card>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {(["coding", "fundamentals", "resume"] as RoundKind[]).map((k) => {
                const r = card.perRound[k];
                return (
                  <Card key={k} className="p-4">
                    <div className="flex items-baseline justify-between">
                      <h2 className="font-semibold">{ROUND_LABEL[k]}</h2>
                      <p className="font-heading text-2xl font-bold">{r ? r.score : "–"}</p>
                    </div>
                    {k === "coding" && r && (
                      <p className={`mt-1 flex items-center gap-1 text-sm ${r.passed ? "text-success" : "text-error"}`}>
                        <Icon name={r.passed ? "check" : "x"} size={16} /> {r.passed ? "cleared" : "not cleared"}
                      </p>
                    )}
                    {k === "resume" && r && r.collegePoints != null && (
                      <p className="mt-1 text-sm">
                        Rubric {r.absolute ?? "–"} · College factor {r.collegePoints}/{r.collegeMax}
                      </p>
                    )}
                    {k === "resume" &&
                      r?.groups?.map((g) => (
                        <p key={g.label} className="mt-1 text-sm text-muted">
                          {g.label}: top {Math.max(1, Math.round(100 - g.percentile))}% ({g.peers} compared)
                        </p>
                      ))}
                    {k === "resume" && r?.compareNote && <p className="mt-1 text-xs text-muted">{r.compareNote}</p>}
                    {!r && <p className="mt-1 text-sm text-muted">Not taken</p>}
                  </Card>
                );
              })}
            </div>

            <Card>
              <h2 className="font-semibold">What went well</h2>
              {card.strengths.length ? (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {card.strengths.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-muted">Nothing stood out yet. Keep practising.</p>
              )}
            </Card>

            <Card>
              <div className="flex items-baseline justify-between">
                <h2 className="font-semibold">Fix these first</h2>
                <span className="text-sm text-muted">Practise</span>
              </div>
              {card.fixes.length ? (
                <ol className="mt-2 divide-y divide-line text-sm">
                  {card.fixes.map((f, i) => (
                    <li key={f.text}>
                      <Link href={f.href} className="flex min-h-11 items-center gap-3 py-2 hover:text-accent">
                        <span className="text-muted">{i + 1}.</span>
                        <span className="flex-1">{f.text}</span>
                        <Icon name="arrowRight" size={16} className="text-muted" />
                      </Link>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="mt-2 text-sm text-muted">No clear weak spots this time.</p>
              )}
            </Card>

            <Card>
              <h2 className="font-semibold">Moments to review</h2>
              {card.moments.length ? (
                <ul className="mt-2 space-y-1 text-sm">
                  {card.moments.map((m) => (
                    <li key={m.time} className="flex min-h-11 items-center gap-3">
                      <Icon name="play" size={16} className="text-accent" />
                      <span className="font-mono">{m.time}</span>
                      <span>{m.text}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-muted">Timestamped moments arrive with the full scorecard in Phase 7.</p>
              )}
            </Card>

            <p className="text-xs text-muted">
              This is practice feedback, not a prediction of a real result. Until the AI judge arrives (Phase 4 and 5), round scores use
              placeholder rules.
            </p>
          </>
        )}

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
