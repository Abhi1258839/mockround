import { Eyebrow } from "@/components/ui/Card";
import type { Problem } from "@/lib/types";

export function ProblemPanel({ problem }: { problem: Problem }) {
  const diff = problem.difficulty[0].toUpperCase() + problem.difficulty.slice(1);
  return (
    <article className="space-y-4 text-sm leading-relaxed">
      <Eyebrow>
        Problem · {diff} · {problem.pattern}
      </Eyebrow>
      <h2 className="text-xl font-semibold">{problem.title}</h2>
      {problem.statement.map((p) => (
        <p key={p}>{p}</p>
      ))}
      <div>
        <h3 className="font-semibold">Examples</h3>
        <ul className="mt-2 space-y-2">
          {problem.examples.map((ex) => (
            <li key={ex.input} className="rounded-xl bg-bg p-3 font-mono text-xs">
              <p>{ex.input}</p>
              <p>→ {ex.output}</p>
              {ex.explanation && <p className="mt-1 font-sans text-muted">{ex.explanation}</p>}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="font-semibold">Constraints</h3>
        <ul className="mt-1 space-y-0.5 font-mono text-xs">
          {problem.constraints.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      </div>
    </article>
  );
}
