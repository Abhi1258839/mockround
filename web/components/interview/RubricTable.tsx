import { EXPLANATION_MAX, hintPenalty } from "@/lib/interview/display";
import type { JudgeReview } from "@/lib/types";

export function RubricTable({
  review,
  explanation,
  explanationPending,
  hintsUsed,
}: {
  review: JudgeReview;
  explanation: number;
  explanationPending: boolean;
  hintsUsed: number;
}) {
  const rows = [
    { label: "Correctness", part: review.correctness },
    { label: "Efficiency", part: review.efficiency },
    { label: "Edge cases", part: review.edgeCases },
    { label: "Code quality", part: review.codeQuality },
  ];
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">Rubric scores</caption>
      <tbody className="divide-y divide-line">
        {rows.map((r) => (
          <tr key={r.label} className="align-top">
            <th scope="row" className="w-32 py-2 pr-3 text-left font-medium">
              {r.label}
            </th>
            <td className="w-16 py-2 pr-3 font-mono whitespace-nowrap">
              {r.part.score}/{r.part.max}
            </td>
            <td className="py-2 text-muted">{r.part.reason}</td>
          </tr>
        ))}
        <tr className="align-top">
          <th scope="row" className="py-2 pr-3 text-left font-medium">
            Explanation
          </th>
          <td className="py-2 pr-3 font-mono whitespace-nowrap">
            {explanation}/{EXPLANATION_MAX}
          </td>
          <td className="py-2 text-muted">{explanationPending ? "Answering follow-ups now" : "Approach and follow-up answers"}</td>
        </tr>
        <tr className="align-top">
          <th scope="row" className="py-2 pr-3 text-left font-medium">
            Hints used
          </th>
          <td className="py-2 pr-3 font-mono">{hintsUsed}</td>
          <td className="py-2 text-muted">{hintsUsed ? `−${hintPenalty(hintsUsed)} points` : "No penalty"}</td>
        </tr>
      </tbody>
    </table>
  );
}
