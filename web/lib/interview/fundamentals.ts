import type { FundamentalsTopic } from "@/lib/types";
import type { FundamentalsResult, SessionState } from "./session";

// Phase 1 fake judge for Round 2: an answer of 8 or more words counts as good.
// Phase 5 replaces this with the LLM judge scoring against key points.
export const GOOD_ANSWER_MIN_WORDS = 8;

export function isGoodAnswer(text: string): boolean {
  return text.trim().split(/\s+/).filter(Boolean).length >= GOOD_ANSWER_MIN_WORDS;
}

/** Results so far, including the topic in progress if the round ended mid-topic. */
export function fundamentalsResultsSoFar(s: SessionState, topics: FundamentalsTopic[]): FundamentalsResult[] {
  const f = s.fundamentals;
  if (f.finished || f.subjectIndex >= topics.length) return f.results;
  if (f.chat.length === 0) return f.results;
  const t = topics[f.subjectIndex];
  return [...f.results, { subject: t.subject, topic: t.topic, depthReached: f.level, skipped: false }];
}
