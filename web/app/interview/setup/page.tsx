"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { MicLevel } from "@/components/interview/MicLevel";
import { CUTOFFS, ROLES, ROUND_MINUTES } from "@/lib/mock/dashboard";
import { MOCK_RESUME } from "@/lib/mock/resume";
import { createSession, saveSession } from "@/lib/interview/session";
import { firstPath, ROUND_LABEL, ROUND_ORDER } from "@/lib/interview/flow";
import type { Difficulty, Language, Mode, RoleId, RoundKind } from "@/lib/types";

const LANGUAGES: { id: Language; label: string }[] = [
  { id: "cpp", label: "C++" },
  { id: "java", label: "Java" },
  { id: "python", label: "Python" },
  { id: "javascript", label: "JavaScript" },
];

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <fieldset className="space-y-3">
      <legend className="font-semibold">
        {n}. {title}
      </legend>
      {children}
    </fieldset>
  );
}

function Choice({
  checked,
  onChange,
  type,
  name,
  children,
}: {
  checked: boolean;
  onChange: () => void;
  type: "radio" | "checkbox";
  name: string;
  children: React.ReactNode;
}) {
  return (
    <label
      className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 text-sm ${
        checked ? "border-accent bg-accent-soft text-accent" : "border-line bg-card"
      }`}
    >
      <input type={type} name={name} checked={checked} onChange={onChange} className="accent-[#3451d1]" />
      {children}
    </label>
  );
}

export default function SetupPage() {
  const router = useRouter();
  const [role, setRole] = useState<RoleId>("sde-intern");
  const [difficulty, setDifficulty] = useState<Difficulty>("standard");
  const [rounds, setRounds] = useState<RoundKind[]>([...ROUND_ORDER]);
  const [resumeName, setResumeName] = useState<string | null>(MOCK_RESUME.fileName);
  const [uploadedNow, setUploadedNow] = useState(false);
  const [mode, setMode] = useState<Mode>("text");
  const [language, setLanguage] = useState<Language>("cpp");
  const fileRef = useRef<HTMLInputElement>(null);

  const needsResume = rounds.includes("resume") && !resumeName;
  const canStart = rounds.length > 0 && !needsResume;

  function toggleRound(r: RoundKind) {
    setRounds((prev) => (prev.includes(r) ? prev.filter((x) => x !== r) : [...prev, r]));
  }

  function start() {
    const s = createSession({ role, difficulty, rounds, mode, language, resumeFileName: resumeName });
    saveSession(s);
    router.push(firstPath(s.config.id, rounds));
  }

  return (
    <div className="min-h-full">
      <header className="border-b border-line bg-card">
        <div className="mx-auto grid max-w-3xl grid-cols-[auto_1fr_auto] items-center px-4 py-2">
          <Link href="/home" className="flex min-h-11 items-center gap-1 text-sm text-muted hover:text-ink">
            <Icon name="arrowLeft" size={16} /> Back
          </Link>
          <h1 className="text-center font-semibold">Set up your interview</h1>
          <span className="w-14" />
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-6">
        <Card className="space-y-7">
          <Step n={1} title="Role">
            <div className="flex flex-wrap gap-2">
              {ROLES.map((r) => (
                <Choice key={r.id} type="radio" name="role" checked={role === r.id} onChange={() => setRole(r.id)}>
                  {r.label}
                </Choice>
              ))}
            </div>
          </Step>

          <Step n={2} title="Difficulty">
            <div className="flex flex-wrap gap-2">
              <Choice type="radio" name="difficulty" checked={difficulty === "standard"} onChange={() => setDifficulty("standard")}>
                Standard: cutoff {CUTOFFS.standard}
              </Choice>
              <Choice type="radio" name="difficulty" checked={difficulty === "top"} onChange={() => setDifficulty("top")}>
                Top product company: cutoff {CUTOFFS.top}
              </Choice>
            </div>
          </Step>

          <Step n={3} title="Rounds">
            <div className="flex flex-wrap gap-2">
              {ROUND_ORDER.map((r) => (
                <Choice key={r} type="checkbox" name="rounds" checked={rounds.includes(r)} onChange={() => toggleRound(r)}>
                  {ROUND_LABEL[r]} ({ROUND_MINUTES[r]} min)
                </Choice>
              ))}
            </div>
            {rounds.length === 0 && <p className="text-sm text-error">Pick at least one round.</p>}
          </Step>

          <Step n={4} title="Resume (needed for round 3)">
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex min-h-11 flex-1 items-center gap-2 rounded-xl border border-line px-3 text-sm">
                <Icon name="file" className="text-muted" />
                {resumeName ? (
                  <span>
                    {resumeName} · {uploadedNow ? "uploaded just now" : `uploaded ${MOCK_RESUME.uploadedDaysAgo} days ago`}
                  </span>
                ) : (
                  <span className="text-muted">No resume yet</span>
                )}
              </div>
              <Button variant="secondary" onClick={() => fileRef.current?.click()}>
                <Icon name="upload" /> {resumeName ? "Replace" : "Upload PDF"}
              </Button>
              <input
                ref={fileRef}
                type="file"
                accept="application/pdf"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    setResumeName(f.name);
                    setUploadedNow(true);
                  }
                }}
              />
            </div>
            <p className="text-xs text-muted">In Phase 1 the file stays in your browser; round 3 uses a sample resume.</p>
            {needsResume && <p className="text-sm text-error">Upload a resume or untick the Resume round.</p>}
          </Step>

          <Step n={5} title="Mode">
            <div className="flex flex-wrap gap-2">
              <Choice type="radio" name="mode" checked={mode === "voice"} onChange={() => setMode("voice")}>
                Voice
                {mode === "voice" && (
                  <span className="ml-1 flex items-center gap-1 text-xs text-muted">
                    (mic check: <MicLevel /> simulated)
                  </span>
                )}
              </Choice>
              <Choice type="radio" name="mode" checked={mode === "text"} onChange={() => setMode("text")}>
                Text only
              </Choice>
            </div>
            {mode === "voice" && (
              <p className="text-xs text-muted">Voice arrives in Phase 6. For now you&apos;ll type, and the screens show where voice goes.</p>
            )}
          </Step>

          <div className="flex flex-wrap items-center gap-3">
            <label htmlFor="lang" className="font-semibold">
              Language for coding:
            </label>
            <select
              id="lang"
              value={language}
              onChange={(e) => setLanguage(e.target.value as Language)}
              className="min-h-11 rounded-xl border border-line bg-card px-3 text-sm"
            >
              {LANGUAGES.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex justify-end">
            <Button onClick={start} disabled={!canStart} className="w-full sm:w-auto">
              Start interview <Icon name="arrowRight" />
            </Button>
          </div>
        </Card>
      </main>
    </div>
  );
}
