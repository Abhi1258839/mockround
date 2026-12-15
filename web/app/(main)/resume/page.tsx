"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Card, Eyebrow } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { LoadState } from "@/components/ui/LoadState";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import type { CollegeOption, ResumeContent, ResumeInfo, ResumeProject } from "@/lib/types";

const input =
  "min-h-11 w-full rounded-xl border border-line bg-card px-3 py-2 text-sm focus:border-accent focus:outline-none";

function blankProject(): ResumeProject {
  return { id: "", name: "", summary: "", stack: [], type: "", ownership: "" };
}

function splitList(text: string): string[] {
  return text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

/** Check and correct what we read from the resume, and set the college used for comparison. */
export default function ResumeCheckPage() {
  const latest = useApi(api.latestResume);
  const profile = useApi(api.profile);
  const [info, setInfo] = useState<ResumeInfo | null>(null);
  const [error, setError] = useState("");
  const current = info ?? latest.data;

  // Poll while the server is still reading the PDF.
  useEffect(() => {
    if (current?.parseStatus !== "pending") return;
    const t = setTimeout(async () => setInfo(await api.latestResume()), 3000);
    return () => clearTimeout(t);
  }, [current]);

  async function readAgain() {
    if (!current) return;
    setError("");
    try {
      setInfo(await api.parseResumeAgain(current.id));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't read it again. Try later.");
    }
  }

  if (!current) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">Your resume</h1>
        {latest.loading || latest.error ? (
          <LoadState loading={latest.loading} error={latest.error} onRetry={latest.reload} />
        ) : (
          <Card>
            <p className="text-sm text-muted">
              No resume yet. Upload one in{" "}
              <Link href="/interview/setup" className="text-accent underline">
                interview setup
              </Link>
              .
            </p>
          </Card>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Check your resume</h1>
        <p className="text-sm text-muted">
          {current.fileName}. Round 3 asks about these projects, so fix anything we read wrong.
        </p>
      </div>

      {current.parseStatus === "pending" && (
        <Card>
          <p className="text-sm text-muted">Reading your resume… this takes about 20 seconds.</p>
        </Card>
      )}
      {current.parseStatus === "failed" && (
        <Card className="bg-warning-soft">
          <p className="text-sm text-warning">{current.parseError ?? "We couldn't read your resume."}</p>
          <Button variant="secondary" className="mt-3" onClick={readAgain}>
            <Icon name="refresh" /> Try reading it again
          </Button>
        </Card>
      )}

      {error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}
      {current.parseStatus !== "pending" && !profile.loading && (
        <ResumeForm
          key={current.id}
          info={current}
          initialCollege={profile.data?.college || current.content?.college || ""}
          onSaved={setInfo}
        />
      )}
    </div>
  );
}

function ResumeForm({
  info,
  initialCollege,
  onSaved,
}: {
  info: ResumeInfo;
  initialCollege: string;
  onSaved: (i: ResumeInfo) => void;
}) {
  const start = info.content ?? { projects: [], skills: [], experience: [] };
  const [draft, setDraft] = useState<ResumeContent>({
    ...start,
    projects: start.projects.length ? start.projects : [blankProject()],
  });
  const [skillsText, setSkillsText] = useState(start.skills.join(", "));
  const [college, setCollege] = useState(initialCollege);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function setProject(i: number, patch: Partial<ResumeProject>) {
    setDraft((d) => ({ ...d, projects: d.projects.map((p, j) => (j === i ? { ...p, ...patch } : p)) }));
  }

  async function save() {
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const body = { ...draft, projects: draft.projects.filter((p) => p.name.trim()), skills: splitList(skillsText) };
      const [saved] = await Promise.all([api.saveResume(info.id, body), api.saveProfile({ name: null, college })]);
      setMessage("Saved. Round 3 will ask about these projects.");
      onSaved(saved);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save. Try again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <Card className="space-y-4">
        <Eyebrow>Projects</Eyebrow>
        {draft.projects.map((p, i) => (
          <div key={i} className="space-y-2 rounded-xl border border-line p-3">
            <div className="flex items-center gap-2">
              <input
                aria-label="Project name"
                className={input}
                placeholder="Project name"
                value={p.name}
                onChange={(e) => setProject(i, { name: e.target.value })}
              />
              <Button
                variant="ghost"
                aria-label="Remove project"
                onClick={() => setDraft({ ...draft, projects: draft.projects.filter((_, j) => j !== i) })}
              >
                <Icon name="x" />
              </Button>
            </div>
            <input
              aria-label="What it does"
              className={input}
              placeholder="What it does, in one line"
              value={p.summary}
              onChange={(e) => setProject(i, { summary: e.target.value })}
            />
            <div className="grid gap-2 sm:grid-cols-2">
              <input
                aria-label="Type of project"
                className={input}
                placeholder="Type, e.g. web app, ML model"
                value={p.type}
                onChange={(e) => setProject(i, { type: e.target.value })}
              />
              <input
                aria-label="Tech stack"
                className={input}
                placeholder="Stack, comma separated"
                defaultValue={p.stack.join(", ")}
                onBlur={(e) => setProject(i, { stack: splitList(e.target.value) })}
              />
            </div>
            <input
              aria-label="What you built yourself"
              className={input}
              placeholder="What you built yourself"
              value={p.ownership}
              onChange={(e) => setProject(i, { ownership: e.target.value })}
            />
          </div>
        ))}
        {draft.projects.length < 8 && (
          <Button variant="secondary" onClick={() => setDraft({ ...draft, projects: [...draft.projects, blankProject()] })}>
            <Icon name="plus" /> Add a project
          </Button>
        )}
      </Card>

      <Card className="space-y-2">
        <Eyebrow>Skills</Eyebrow>
        <textarea
          aria-label="Skills"
          rows={2}
          className={input}
          value={skillsText}
          placeholder="C++, Python, React, ..."
          onChange={(e) => setSkillsText(e.target.value)}
        />
      </Card>

      <CollegePicker value={college} onChange={setCollege} fromResume={!!info.content?.college && college === info.content.college} />

      {error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}
      {message && <p className="text-sm text-success">{message}</p>}
      <div className="flex flex-wrap justify-end gap-2">
        <Link href="/interview/setup" className="flex min-h-11 items-center px-3 text-sm text-accent underline">
          Back to setup
        </Link>
        <Button onClick={save} disabled={saving}>
          {saving ? "Saving…" : "Save"}
        </Button>
      </div>
    </>
  );
}

const TIER_LABEL: Record<CollegeOption["tier"], string> = {
  iit: "IIT",
  nit: "NIT",
  iiit: "IIIT",
  govt: "Government",
  private: "Private",
};

/** Pick your college from the NIRF list, or type another (it then counts as a private college). */
function CollegePicker({
  value,
  onChange,
  fromResume,
}: {
  value: string;
  onChange: (v: string) => void;
  fromResume: boolean;
}) {
  const list = useApi(api.colleges);
  const options = list.data ?? [];
  const match = options.find((c) => c.name.toLowerCase() === value.trim().toLowerCase());
  return (
    <Card className="space-y-2">
      <Eyebrow>College</Eyebrow>
      {fromResume && <p className="text-sm text-muted">Read from your resume. Confirm it, or pick the right one.</p>}
      <input
        aria-label="College"
        list="college-options"
        className={input}
        placeholder="Start typing, e.g. National Institute of Technology Warangal"
        value={value}
        maxLength={120}
        onChange={(e) => onChange(e.target.value)}
      />
      <datalist id="college-options">
        {options.map((c) => (
          <option key={c.name} value={c.name}>
            {TIER_LABEL[c.tier]}
            {c.nirfRank ? ` · NIRF #${c.nirfRank}` : ""}
          </option>
        ))}
      </datalist>
      {value.trim() && (
        <p className="text-sm text-muted">
          {match
            ? `${TIER_LABEL[match.tier]}${match.nirfRank ? ` · NIRF 2025 Engineering rank ${match.nirfRank}` : " · not in the NIRF top 100"}`
            : "Not on our list, so it counts as a private college with no NIRF rank."}
        </p>
      )}
      <p className="text-xs text-muted">
        Your college is part of your Round 3 score (the scorecard shows exactly how many points), and it sets who you are
        compared with: your college, your tier, and the tiers above it. Other students never see your answers or projects.
      </p>
    </Card>
  );
}
