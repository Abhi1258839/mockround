// Display-only mirrors of the server's scoring constants (api/app/services/scoring.py).
// The server does the real arithmetic; these only let the review screen show the
// explanation score rising as follow-ups are answered, before the next request.

export const MAX_HINTS = 3;
export const HINT_PENALTY = 5;
export const EXPLANATION_MAX = 25;
export const FOLLOWUPS_PER_PROBLEM = 4;

export function hintPenalty(hintsUsed: number): number {
  return Math.min(15, Math.max(0, hintsUsed) * HINT_PENALTY);
}

export function explanationEstimate(approachGiven: boolean, followupsAnswered: number): number {
  const answered = Math.max(0, Math.min(FOLLOWUPS_PER_PROBLEM, followupsAnswered));
  return Math.min(EXPLANATION_MAX, (approachGiven ? 5 : 0) + answered * 5);
}

// Phase 2 stand-in for Round 2's judge (Phase 5): an answer of 8 or more words counts as good.
export const GOOD_ANSWER_MIN_WORDS = 8;
export function isGoodAnswer(text: string): boolean {
  return text.trim().split(/\s+/).filter(Boolean).length >= GOOD_ANSWER_MIN_WORDS;
}
