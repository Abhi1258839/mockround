"use client";

import Link from "next/link";
import { Card, Eyebrow } from "@/components/ui/Card";
import { LinkButton } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { LoadState } from "@/components/ui/LoadState";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { ROUND_MINUTES } from "@/lib/interview/flow";

const dash = (n: number | null) => (n === null ? "–" : n);

export default function HomePage() {
  const { data: h, error, loading, reload } = useApi(api.home);
  if (!h) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const r = h.readiness;
  const totalMinutes = ROUND_MINUTES.coding + ROUND_MINUTES.fundamentals + ROUND_MINUTES.resume;
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold sm:text-3xl">Hi {h.user.name}</h1>
        {h.placementSeasonInDays !== null && (
          <p className="mt-1 text-muted">Placement season starts in {h.placementSeasonInDays} days</p>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-[3fr_2fr]">
        <Card>
          <div className="flex items-baseline justify-between">
            <h2 className="font-semibold">Interview readiness</h2>
            <p className="font-heading text-2xl font-bold">
              {r ? r.overall : "–"}
              <span className="text-base font-normal text-muted">/100</span>
            </p>
          </div>
          <div className="mt-3">
            <ProgressBar value={r?.overall ?? 0} label="Interview readiness" />
          </div>
          {r ? (
            <>
              <p className="mt-3 text-sm text-muted">
                Coding {dash(r.coding)} · Fundamentals {dash(r.fundamentals)} · CV {dash(r.resume)}
              </p>
              {r.trend && <p className="mt-1 text-sm font-medium text-success">{r.trend}</p>}
            </>
          ) : (
            <p className="mt-3 text-sm text-muted">Finish your first mock interview to see your readiness.</p>
          )}
        </Card>

        <Card className="flex flex-col">
          <h2 className="font-semibold">Start a mock interview</h2>
          <p className="mt-1 text-sm text-muted">{h.defaultRoleLabel} · 3 rounds</p>
          <p className="text-sm text-muted">~{totalMinutes} min</p>
          <LinkButton href="/interview/setup" className="mt-4 w-full md:mt-auto">
            Start interview <Icon name="arrowRight" />
          </LinkButton>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Your weak spots</h2>
          {h.weakSpots.length === 0 ? (
            <p className="mt-2 text-sm text-muted">Your weakest topics show up here after a fundamentals round.</p>
          ) : (
            <ul className="mt-2 divide-y divide-line">
              {h.weakSpots.map((w) => (
                <li key={w.label}>
                  <Link href={w.href} className="flex min-h-11 items-center gap-3 py-2 hover:text-accent">
                    <span className="flex-1 text-sm">{w.label}</span>
                    <span className="text-sm font-semibold text-warning">{w.percent}%</span>
                    <Icon name="arrowRight" size={16} className="text-muted" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <h2 className="font-semibold">Recent interviews</h2>
          {h.recent.length === 0 ? (
            <p className="mt-2 text-sm text-muted">No interviews yet.</p>
          ) : (
            <ul className="mt-2 divide-y divide-line">
              {h.recent.map((i) => (
                <li key={i.id}>
                  <Link
                    href={`/interview/${i.id}/scorecard`}
                    className="flex min-h-11 items-center gap-3 py-2 text-sm hover:text-accent"
                  >
                    <span className="w-14 text-muted">{i.date}</span>
                    <span className="flex-1">{i.role}</span>
                    <span className="font-semibold">{i.score}</span>
                    <Badge tone={i.passed ? "success" : "error"}>{i.passed ? "PASS" : "FAIL"}</Badge>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card className="bg-accent-soft">
        <Eyebrow>Your batch this week</Eyebrow>
        <p className="mt-1 text-sm">
          {h.batch.mostMissed && <>Most missed: &ldquo;{h.batch.mostMissed}&rdquo; · </>}
          {h.batch.interviewsThisWeek} mock interview{h.batch.interviewsThisWeek === 1 ? "" : "s"} taken
        </p>
      </Card>
    </div>
  );
}
