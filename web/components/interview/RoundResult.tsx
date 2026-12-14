import { Card } from "@/components/ui/Card";
import { Button, LinkButton } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import type { RoundOneResult } from "@/lib/types";

export function RoundResult({
  result,
  nextLabel,
  onContinue,
  onContinuePractice,
  feedbackHref,
  busy = false,
  hasNext = true,
}: {
  result: RoundOneResult;
  nextLabel: string;
  onContinue: () => void;
  onContinuePractice: () => void;
  feedbackHref: string;
  busy?: boolean;
  hasNext?: boolean;
}) {
  return (
    <Card className="mx-auto max-w-md space-y-3">
      <h2 className="text-lg font-semibold">Round 1 result</h2>
      <p className="text-sm">
        {result.scores.map((s, i) => (
          <span key={i} className="mr-4">
            Problem {i + 1}: <span className="font-semibold">{s}</span>
          </span>
        ))}
      </p>
      <p className="text-sm">
        Average {result.average} · Cutoff {result.cutoff}
      </p>
      <p className="text-sm">
        Fully correct solution:{" "}
        {result.fullyCorrectIndex !== null ? `yes (problem ${result.fullyCorrectIndex + 1})` : "no"}
      </p>
      {result.cleared ? (
        <>
          <p className="flex items-center gap-2 rounded-xl bg-success-soft px-3 py-2 font-semibold text-success">
            <Icon name="check" /> You cleared the coding round
          </p>
          <Button onClick={onContinue} className="w-full" disabled={busy}>
            {nextLabel} <Icon name="arrowRight" />
          </Button>
        </>
      ) : (
        <>
          <p className="flex items-center gap-2 rounded-xl bg-error-soft px-3 py-2 font-semibold text-error">
            <Icon name="x" /> Not cleared this time
          </p>
          <ol className="list-decimal space-y-1 pl-5 text-sm">
            {result.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ol>
          <div className="flex flex-wrap gap-2">
            <LinkButton href={feedbackHref} variant="secondary">
              See full feedback
            </LinkButton>
            <LinkButton href="/practice" variant="secondary">
              Practise these patterns
            </LinkButton>
          </div>
          <Button variant="ghost" onClick={onContinuePractice} className="w-full" disabled={busy}>
            {hasNext ? `${nextLabel} in practice mode` : nextLabel} <Icon name="arrowRight" />
          </Button>
        </>
      )}
    </Card>
  );
}
