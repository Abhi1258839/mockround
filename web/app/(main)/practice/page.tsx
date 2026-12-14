import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { MOCK_PRACTICE } from "@/lib/mock/dashboard";

export default function PracticePage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Practice</h1>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary">Coding problem</Button>
        <Button variant="secondary">One fundamentals topic</Button>
        <Button variant="secondary">Resume questions only</Button>
      </div>
      <p className="text-sm text-muted">Single-skill practice opens in Phase 7. These menus show the layout with sample data.</p>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Coding by pattern</h2>
          <ul className="mt-2 divide-y divide-line">
            {MOCK_PRACTICE.patterns.map((p) => (
              <li key={p.label} className="flex min-h-11 items-center justify-between py-2 text-sm">
                <span>{p.label}</span>
                <span className="text-muted">
                  {p.done}/{p.total} done
                </span>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <h2 className="font-semibold">Fundamentals by subject</h2>
          <ul className="mt-2 space-y-3">
            {MOCK_PRACTICE.subjects.map((s) => (
              <li key={s.label} className="grid grid-cols-[4rem_1fr_3rem] items-center gap-3 text-sm">
                <span>{s.label}</span>
                <ProgressBar value={s.percent} label={`${s.label} mastery`} />
                <span className="text-right text-muted">{s.percent}%</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}
