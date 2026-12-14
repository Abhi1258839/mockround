"use client";

import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { LoadState } from "@/components/ui/LoadState";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";

export default function PracticePage() {
  const patterns = useApi(api.practicePatterns);
  const topics = useApi(api.practiceTopics);
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Practice</h1>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" disabled title="Arrives in Phase 7">Coding problem</Button>
        <Button variant="secondary" disabled title="Arrives in Phase 7">One fundamentals topic</Button>
        <Button variant="secondary" disabled title="Arrives in Phase 7">Resume questions only</Button>
      </div>
      <p className="text-sm text-muted">Single-skill practice opens in Phase 7. Your progress below is real.</p>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Coding by pattern</h2>
          {patterns.data ? (
            <ul className="mt-2 divide-y divide-line">
              {patterns.data.map((p) => (
                <li key={p.label} className="flex min-h-11 items-center justify-between py-2 text-sm">
                  <span>{p.label}</span>
                  <span className="text-muted">
                    {p.done}/{p.total} done
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <LoadState loading={patterns.loading} error={patterns.error} onRetry={patterns.reload} />
          )}
        </Card>
        <Card>
          <h2 className="font-semibold">Fundamentals by subject</h2>
          {topics.data ? (
            <ul className="mt-2 space-y-3">
              {topics.data.map((s) => (
                <li key={s.label} className="grid grid-cols-[7rem_1fr_3rem] items-center gap-3 text-sm">
                  <span>{s.label}</span>
                  <ProgressBar value={s.percent} label={`${s.label} mastery`} />
                  <span className="text-right text-muted">{s.percent}%</span>
                </li>
              ))}
            </ul>
          ) : (
            <LoadState loading={topics.loading} error={topics.error} onRetry={topics.reload} />
          )}
        </Card>
      </div>
    </div>
  );
}
