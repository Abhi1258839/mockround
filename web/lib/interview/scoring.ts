import type { JudgeReview, RoundKind } from "@/lib/types";
import type { FundamentalsResult } from "./session";

// Scoring rules from CLAUDE.md 8.4, 9 and 11. The judge output is fake in Phase 1,
// but the arithmetic here is the real arithmetic and is unit tested.

export const HINT_PENALTY = 5;
export const MAX_HINT_PENALTY = 15;
export const MAX_HINTS = 3;
export const EXPLANATION_MAX = 25;
export const FOLLOWUPS_PER_PROBLEM = 4;

/**
 * Phase 1 stand-in for the judge's explanation score: 5 for explaining the approach
 * before coding, 5 per follow-up answered. Phase 4 replaces this with the judge.
 */
export function explanationScore(approachGiven: boolean, followupsAnswered: number): number {
  const answered = Math.max(0, Math.min(FOLLOWUPS_PER_PROBLEM, followupsAnswered));
  return Math.min(EXPLANATION_MAX, (approachGiven ? 5 : 0) + answered * 5);
}

export function hintPenalty(hintsUsed: number): number {
  return Math.min(MAX_HINT_PENALTY, Math.max(0, hintsUsed) * HINT_PENALTY);
}

/** Sum of the rubric parts the judge scores from the code alone (max 75). */
export function codeOnlyScore(review: JudgeReview): number {
  return (
    review.correctness.score + review.efficiency.score + review.edgeCases.score + review.codeQuality.score
  );
}

export function problemScore(review: JudgeReview, explanation: number, hintsUsed: number): number {
  const raw = codeOnlyScore(review) + explanation - hintPenalty(hintsUsed);
  return Math.max(0, Math.min(100, raw));
}

export interface RoundOneResult {
  scores: number[];
  average: number;
  cutoff: number;
  anyFullyCorrect: boolean;
  fullyCorrectIndex: number | null;
  cleared: boolean;
  reasons: string[];
}

/** Cutoff rule: average ≥ cutoff AND at least one problem fully correct. */
export function roundOneResult(
  scores: number[],
  fullyCorrect: boolean[],
  cutoff: number,
  reviews: (JudgeReview | null)[] = [],
  hintsUsed: number[] = [],
): RoundOneResult {
  const average = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : 0;
  const idx = fullyCorrect.findIndex(Boolean);
  const anyFullyCorrect = idx !== -1;
  const cleared = average >= cutoff && anyFullyCorrect;
  return {
    scores,
    average: Math.round(average * 10) / 10,
    cutoff,
    anyFullyCorrect,
    fullyCorrectIndex: anyFullyCorrect ? idx : null,
    cleared,
    reasons: cleared ? [] : biggestReasons(average, cutoff, anyFullyCorrect, reviews, hintsUsed),
  };
}

function biggestReasons(
  average: number,
  cutoff: number,
  anyFullyCorrect: boolean,
  reviews: (JudgeReview | null)[],
  hintsUsed: number[],
): string[] {
  const out: { lost: number; text: string }[] = [];
  if (!anyFullyCorrect) out.push({ lost: 100, text: "Neither solution was fully correct on the tricky inputs." });
  reviews.forEach((r, i) => {
    if (!r) {
      out.push({ lost: 99, text: `Problem ${i + 1} wasn't submitted.` });
      return;
    }
    const parts = [
      { lost: r.correctness.max - r.correctness.score, text: `Problem ${i + 1}: ${r.correctness.reason}` },
      { lost: r.edgeCases.max - r.edgeCases.score, text: `Problem ${i + 1}: ${r.edgeCases.reason}` },
    ];
    out.push(...parts);
  });
  const hints = hintsUsed.reduce((a, b) => a + b, 0);
  if (hints > 0) out.push({ lost: hintPenalty(hints), text: `${hints} hint${hints > 1 ? "s" : ""} used (−${HINT_PENALTY} each).` });
  if (average < cutoff && out.length === 0) out.push({ lost: cutoff - average, text: `Average below the cutoff of ${cutoff}.` });
  return out
    .filter((r) => r.lost > 0)
    .sort((a, b) => b.lost - a.lost)
    .slice(0, 2)
    .map((r) => r.text);
}

/** Round 2: each topic scores by the depth reached; the round is the mean over topics covered. */
export function fundamentalsScore(results: FundamentalsResult[]): number {
  if (!results.length) return 0;
  const per = results.map((r) => (r.skipped ? 0 : (r.depthReached / 4) * 100));
  return Math.round(per.reduce((a, b) => a + b, 0) / per.length);
}

/** Phase 1 stand-in for the resume judge: more ladder steps answered, higher score. */
export function resumeScore(answered: number): number {
  return Math.min(100, Math.round(40 + answered * 4.5));
}

export const ROUND_WEIGHTS: Record<RoundKind, number> = { coding: 0.5, fundamentals: 0.3, resume: 0.2 };

/** Overall = weighted average over the rounds actually taken (weights renormalised). */
export function overallScore(perRound: Partial<Record<RoundKind, number>>): number {
  const kinds = (Object.keys(perRound) as RoundKind[]).filter((k) => perRound[k] !== undefined);
  const totalW = kinds.reduce((a, k) => a + ROUND_WEIGHTS[k], 0);
  if (!totalW) return 0;
  const sum = kinds.reduce((a, k) => a + (perRound[k] ?? 0) * ROUND_WEIGHTS[k], 0);
  return Math.round(sum / totalW);
}

export function verdict(overall: number, roleLabel: string, difficultyLabel: string): string {
  if (overall >= 75) return `Strong: likely to clear a ${difficultyLabel} ${roleLabel} loop`;
  if (overall >= 60) return `Likely to clear a ${difficultyLabel} ${roleLabel} loop`;
  if (overall >= 45) return `Borderline for a ${difficultyLabel} ${roleLabel} loop`;
  return `Not ready yet for a ${difficultyLabel} ${roleLabel} loop`;
}
