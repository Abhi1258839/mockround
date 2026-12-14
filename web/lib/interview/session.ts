import type { ChatMessage, FundamentalsResult, Language } from "@/lib/types";

// What the browser keeps for itself during an interview: the chat transcript and where the
// scripted conversation is. Everything that's scored (problems, hints, submissions, round
// results, the scorecard) lives on the server; see SessionView in lib/types.ts.
// Saved to sessionStorage so a refresh keeps the conversation. Phase 4 moves the transcript
// to the server (turns table) when the live interviewer arrives over the WebSocket.

export interface LocalProblem {
  code: string;
  language: Language;
  approachGiven: boolean;
  chat: ChatMessage[];
  followupChat: ChatMessage[];
  followupIndex: number;
  followupsAnswered: number;
}

export interface LocalState {
  coding: { problems: LocalProblem[] };
  fundamentals: {
    subjectIndex: number;
    level: number; // 0-3, current level index
    nudged: boolean;
    chat: ChatMessage[];
    results: FundamentalsResult[];
    finished: boolean;
  };
  resume: {
    claimIndex: number;
    step: number; // 0-6, ladder step index
    answered: number;
    chat: ChatMessage[];
    finished: boolean;
  };
}

export function newId(prefix = "m"): string {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

function emptyProblem(language: Language): LocalProblem {
  return { code: "", language, approachGiven: false, chat: [], followupChat: [], followupIndex: 0, followupsAnswered: 0 };
}

export function createLocal(language: Language, problems = 2): LocalState {
  return {
    coding: { problems: Array.from({ length: problems }, () => emptyProblem(language)) },
    fundamentals: { subjectIndex: 0, level: 0, nudged: false, chat: [], results: [], finished: false },
    resume: { claimIndex: 0, step: 0, answered: 0, chat: [], finished: false },
  };
}

const KEY = (id: string) => `mockround.local.${id}`;

export function saveLocal(id: string, s: LocalState): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.setItem(KEY(id), JSON.stringify(s));
}

export function loadLocal(id: string): LocalState | null {
  if (typeof window === "undefined") return null;
  const raw = window.sessionStorage.getItem(KEY(id));
  if (!raw) return null;
  try {
    return JSON.parse(raw) as LocalState;
  } catch {
    return null;
  }
}

/** Results so far in Round 2, including the topic in progress if the round ends mid-topic. */
export function fundamentalsResultsSoFar(f: LocalState["fundamentals"], subjects: { subject: string; topic: string }[]): FundamentalsResult[] {
  if (f.finished || f.subjectIndex >= subjects.length || f.chat.length === 0) return f.results;
  const t = subjects[f.subjectIndex];
  return [...f.results, { subject: t.subject, topic: t.topic, depthReached: f.level, skipped: false }];
}
