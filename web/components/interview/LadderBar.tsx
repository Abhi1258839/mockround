import { LADDER_STEPS } from "@/lib/types";

export function LadderBar({ step }: { step: number }) {
  return (
    <ol className="flex flex-wrap items-center gap-1 text-sm" aria-label="Questioning ladder">
      <li className="mr-1 text-muted">Ladder:</li>
      {LADDER_STEPS.map((s, i) => (
        <li key={s} className="flex items-center gap-1">
          <span
            aria-current={i === step ? "step" : undefined}
            className={`rounded-full px-2.5 py-0.5 ${
              i === step ? "bg-accent text-white" : i < step ? "text-ink" : "text-muted"
            }`}
          >
            {s}
          </span>
          {i < LADDER_STEPS.length - 1 && <span className="text-muted" aria-hidden="true">→</span>}
        </li>
      ))}
    </ol>
  );
}
