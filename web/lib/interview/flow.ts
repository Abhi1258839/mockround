import type { RoundKind } from "@/lib/types";

// Round order and navigation. The rounds a student selected in Setup decide the path.

/** Round lengths in minutes (CLAUDE.md section 1). */
export const ROUND_MINUTES: Record<RoundKind, number> = { coding: 45, fundamentals: 15, resume: 10 };

export const ROUND_ORDER: RoundKind[] = ["coding", "fundamentals", "resume"];

export const ROUND_LABEL: Record<RoundKind, string> = {
  coding: "Coding",
  fundamentals: "Fundamentals",
  resume: "Resume",
};

export function orderedRounds(selected: RoundKind[]): RoundKind[] {
  return ROUND_ORDER.filter((r) => selected.includes(r));
}

export function roundNumber(selected: RoundKind[], round: RoundKind): number {
  return orderedRounds(selected).indexOf(round) + 1;
}

/** The round after `current`, or null when the interview is over. */
export function nextRound(selected: RoundKind[], current: RoundKind): RoundKind | null {
  const order = orderedRounds(selected);
  const i = order.indexOf(current);
  return i === -1 || i + 1 >= order.length ? null : order[i + 1];
}

export function roundPath(sessionId: string, round: RoundKind | "scorecard"): string {
  return `/interview/${sessionId}/${round}`;
}

export function pathAfter(sessionId: string, selected: RoundKind[], current: RoundKind): string {
  return roundPath(sessionId, nextRound(selected, current) ?? "scorecard");
}

export function firstPath(sessionId: string, selected: RoundKind[]): string {
  const first = orderedRounds(selected)[0];
  return roundPath(sessionId, first ?? "scorecard");
}

/** mm:ss for a countdown. */
export function formatClock(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

/** Where to go for a session's current state. */
export function currentPath(sessionId: string, status: string, current: RoundKind | null): string {
  return status !== "active" || !current ? roundPath(sessionId, "scorecard") : roundPath(sessionId, current);
}

/** Server timestamps are ISO strings; timers work in epoch milliseconds. */
export function toMillis(iso: string | null | undefined): number | undefined {
  return iso ? Date.parse(iso) : undefined;
}
