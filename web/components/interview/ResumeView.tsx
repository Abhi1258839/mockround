import { Eyebrow } from "@/components/ui/Card";
import type { ParsedResume } from "@/lib/types";

export function ResumeView({ resume, activeProjectId }: { resume: ParsedResume; activeProjectId: string | null }) {
  return (
    <div className="space-y-4 text-sm">
      <Eyebrow>Your resume</Eyebrow>
      <div>
        <h3 className="font-semibold">Projects</h3>
        <ul className="mt-2 space-y-2">
          {resume.projects.map((p) => {
            const active = p.id === activeProjectId;
            return (
              <li
                key={p.id}
                aria-current={active ? "true" : undefined}
                className={`rounded-xl border-l-4 p-3 ${active ? "border-accent bg-accent-soft" : "border-transparent bg-bg"}`}
              >
                <p className="font-medium">{p.name}</p>
                <p className="text-muted">{p.summary}</p>
                {active && <p className="mt-1 text-xs text-accent">Being discussed</p>}
              </li>
            );
          })}
        </ul>
      </div>
      <div>
        <h3 className="font-semibold">Skills</h3>
        <p className="mt-1 text-muted">{resume.skills.join(", ")}</p>
      </div>
      {resume.experience.length > 0 && (
        <div>
          <h3 className="font-semibold">Experience</h3>
          <ul className="mt-1 text-muted">
            {resume.experience.map((e) => (
              <li key={e.org}>
                {e.title}, {e.org} ({e.period})
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
