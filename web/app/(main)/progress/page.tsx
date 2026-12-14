"use client";

import { Card } from "@/components/ui/Card";
import { LoadState } from "@/components/ui/LoadState";
import { ScoreChart } from "@/components/ScoreChart";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";

function Change({ label, from, to, lowerIsBetter = false }: { label: string; from: number; to: number; lowerIsBetter?: boolean }) {
  const better = lowerIsBetter ? to < from : to > from;
  return (
    <span className="whitespace-nowrap">
      {label} {from}→<span className={`font-semibold ${better ? "text-success" : "text-warning"}`}>{to}</span>
    </span>
  );
}

export default function ProgressPage() {
  const { data: p, error, loading, reload } = useApi(api.progress);
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Progress</h1>
      {!p ? (
        <LoadState loading={loading} error={error} onRetry={reload} />
      ) : p.overallByInterview.length === 0 ? (
        <Card>
          <p className="text-sm text-muted">Finish a mock interview and your scores will be charted here.</p>
        </Card>
      ) : (
        <>
          <Card>
            <h2 className="font-semibold">Overall score by interview</h2>
            <div className="mt-3">
              <ScoreChart values={p.overallByInterview} />
            </div>
          </Card>
          <Card>
            <dl className="grid gap-4 text-sm sm:grid-cols-[8rem_1fr]">
              <dt className="font-semibold">By area</dt>
              <dd className="flex flex-wrap gap-x-5 gap-y-1">
                {p.byArea.map((a) => (
                  <Change key={a.label} {...a} />
                ))}
              </dd>
              <dt className="font-semibold">Habits</dt>
              <dd className="flex flex-wrap gap-x-5 gap-y-1">
                {p.habits.length ? p.habits.map((h) => <Change key={h.label} {...h} lowerIsBetter />) : <span className="text-muted">–</span>}
              </dd>
              <dt className="font-semibold">Batch rank</dt>
              <dd>{p.batchRank ?? "–"}</dd>
            </dl>
          </Card>
        </>
      )}
    </div>
  );
}
