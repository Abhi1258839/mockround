import { MOCK_REVIEWS } from "@/lib/mock/problems";
import type { JudgeReview } from "@/lib/types";
import { explanationScore, problemScore, roundOneResult, type RoundOneResult } from "./scoring";
import type { CodingProblemState, SessionState } from "./session";

// Glue between session state and the scoring rules for Round 1.

export function explanationFor(p: CodingProblemState): number {
  return explanationScore(p.approachGiven, p.followupsAnswered);
}

/** A problem that was never submitted scores 0. */
export function problemScoreFor(p: CodingProblemState, review: JudgeReview): number {
  if (!p.submitted) return 0;
  return problemScore(review, explanationFor(p), p.hintsUsed);
}

export function codingRoundResult(s: SessionState, cutoff: number, reviews: JudgeReview[] = MOCK_REVIEWS): RoundOneResult {
  const ps = s.coding.problems;
  return roundOneResult(
    ps.map((p, i) => problemScoreFor(p, reviews[i])),
    ps.map((p, i) => p.submitted && reviews[i].fullyCorrect),
    cutoff,
    ps.map((p, i) => (p.submitted ? reviews[i] : null)),
    ps.map((p) => p.hintsUsed),
  );
}
