"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { LoadState } from "@/components/ui/LoadState";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/useApi";

const FIELD = "min-h-11 w-full rounded-xl border border-line bg-card px-3 text-sm";

function AddExperience({ onAdded }: { onAdded: () => void }) {
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("SDE intern");
  const [month, setMonth] = useState("");
  const [onCampus, setOnCampus] = useState(true);
  const [rounds, setRounds] = useState("");
  const [topics, setTopics] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.addExperience({
        company,
        role,
        month,
        onCampus,
        rounds,
        topics: topics.split(",").map((t) => t.trim()).filter(Boolean),
      });
      onAdded();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save. Try again.");
      setBusy(false);
    }
  }

  return (
    <Card>
      <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
        <label className="space-y-1 text-sm">
          <span className="font-medium">Company</span>
          <input required maxLength={80} value={company} onChange={(e) => setCompany(e.target.value)} className={FIELD} />
        </label>
        <label className="space-y-1 text-sm">
          <span className="font-medium">Role</span>
          <input required maxLength={80} value={role} onChange={(e) => setRole(e.target.value)} className={FIELD} />
        </label>
        <label className="space-y-1 text-sm">
          <span className="font-medium">Month</span>
          <input required type="month" value={month} onChange={(e) => setMonth(e.target.value)} className={FIELD} />
        </label>
        <label className="flex items-center gap-2 self-end text-sm">
          <input type="checkbox" checked={onCampus} onChange={(e) => setOnCampus(e.target.checked)} className="h-5 w-5 accent-[#3451d1]" />
          On-campus
        </label>
        <label className="space-y-1 text-sm sm:col-span-2">
          <span className="font-medium">Rounds</span>
          <input maxLength={300} placeholder="OA → 2 technical → HR" value={rounds} onChange={(e) => setRounds(e.target.value)} className={FIELD} />
        </label>
        <label className="space-y-1 text-sm sm:col-span-2">
          <span className="font-medium">Topics asked (comma-separated)</span>
          <input placeholder="sliding window, BFS on grid, DBMS indexing" value={topics} onChange={(e) => setTopics(e.target.value)} className={FIELD} />
        </label>
        <p className="text-xs text-muted sm:col-span-2">Don&apos;t include interviewers&apos; names. Experiences are checked before others can see them.</p>
        {error && <p className="text-sm text-error sm:col-span-2">{error}</p>}
        <Button type="submit" disabled={busy} className="sm:col-span-2 sm:justify-self-end">
          {busy ? "Saving…" : "Submit for review"}
        </Button>
      </form>
    </Card>
  );
}

export default function ExperiencesPage() {
  const { data, error, loading, reload } = useApi(api.experiences);
  const [adding, setAdding] = useState(false);
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Interview experiences</h1>
        <Button variant="secondary" onClick={() => setAdding((a) => !a)}>
          <Icon name={adding ? "x" : "plus"} /> {adding ? "Cancel" : "Add yours (2 min)"}
        </Button>
      </div>
      {adding && (
        <AddExperience
          onAdded={() => {
            setAdding(false);
            reload();
          }}
        />
      )}
      {!data ? (
        <LoadState loading={loading} error={error} onRetry={reload} />
      ) : data.length === 0 ? (
        <Card>
          <p className="text-sm text-muted">No experiences yet. Be the first to add one.</p>
        </Card>
      ) : (
        <div className="space-y-4">
          {data.map((e) => (
            <Card key={e.id} as="article">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-semibold">
                  {e.company} · {e.role} · {e.month} · {e.onCampus ? "on-campus" : "off-campus"}
                </h2>
                {!e.approved && <Badge tone="warning">Waiting for review</Badge>}
              </div>
              {e.rounds && (
                <p className="mt-2 text-sm">
                  <span className="text-muted">Rounds:</span> {e.rounds}
                </p>
              )}
              {e.topics.length > 0 && (
                <p className="text-sm">
                  <span className="text-muted">Topics:</span> {e.topics.join(", ")}
                </p>
              )}
              <LinkButton href="/interview/setup" variant="secondary" className="mt-3">
                Practise a similar mock <Icon name="arrowRight" />
              </LinkButton>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
