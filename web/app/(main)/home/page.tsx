import Link from "next/link";
import { Card, Eyebrow } from "@/components/ui/Card";
import { LinkButton } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import {
  MOCK_BATCH_INSIGHT,
  MOCK_READINESS,
  MOCK_RECENT,
  MOCK_USER,
  MOCK_WEAK_SPOTS,
  ROUND_MINUTES,
} from "@/lib/mock/dashboard";

export default function HomePage() {
  const r = MOCK_READINESS;
  const totalMinutes = ROUND_MINUTES.coding + ROUND_MINUTES.fundamentals + ROUND_MINUTES.resume;
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold sm:text-3xl">Hi {MOCK_USER.name}</h1>
        <p className="mt-1 text-muted">Placement season starts in {MOCK_USER.placementSeasonInDays} days</p>
      </div>

      <div className="grid gap-4 md:grid-cols-[3fr_2fr]">
        <Card>
          <div className="flex items-baseline justify-between">
            <h2 className="font-semibold">Interview readiness</h2>
            <p className="font-heading text-2xl font-bold">
              {r.overall}
              <span className="text-base font-normal text-muted">/100</span>
            </p>
          </div>
          <div className="mt-3">
            <ProgressBar value={r.overall} label="Interview readiness" />
          </div>
          <p className="mt-3 text-sm text-muted">
            Coding {r.coding} · Fundamentals {r.fundamentals} · CV {r.resume}
          </p>
          <p className="mt-1 text-sm font-medium text-success">{r.trend}</p>
        </Card>

        <Card className="flex flex-col">
          <h2 className="font-semibold">Start a mock interview</h2>
          <p className="mt-1 text-sm text-muted">SDE intern · 3 rounds</p>
          <p className="text-sm text-muted">~{totalMinutes} min</p>
          <LinkButton href="/interview/setup" className="mt-4 w-full md:mt-auto">
            Start interview <Icon name="arrowRight" />
          </LinkButton>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Your weak spots</h2>
          <ul className="mt-2 divide-y divide-line">
            {MOCK_WEAK_SPOTS.map((w) => (
              <li key={w.label}>
                <Link href={w.href} className="flex min-h-11 items-center gap-3 py-2 hover:text-accent">
                  <span className="flex-1 text-sm">{w.label}</span>
                  <span className="text-sm font-semibold text-warning">{w.percent}%</span>
                  <Icon name="arrowRight" size={16} className="text-muted" />
                </Link>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <h2 className="font-semibold">Recent interviews</h2>
          <ul className="mt-2 divide-y divide-line">
            {MOCK_RECENT.map((i) => (
              <li key={i.id} className="flex min-h-11 items-center gap-3 py-2 text-sm">
                <span className="w-14 text-muted">{i.date}</span>
                <span className="flex-1">{i.role}</span>
                <span className="font-semibold">{i.score}</span>
                <Badge tone={i.passed ? "success" : "error"}>{i.passed ? "PASS" : "FAIL"}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="bg-accent-soft">
        <Eyebrow>Your batch this week</Eyebrow>
        <p className="mt-1 text-sm">
          Most missed: &ldquo;{MOCK_BATCH_INSIGHT.mostMissed}&rdquo; · {MOCK_BATCH_INSIGHT.interviewsThisWeek} mock
          interviews taken
        </p>
      </Card>
    </div>
  );
}
