import type { ChatMessage, Difficulty, Language, Mode, RoleId, RoundKind } from "@/lib/types";

// Local interview state for Phase 1. In Phase 4 this lives in Redis on the server
// and arrives over the WebSocket; the shape is kept close to that on purpose.

export interface SessionConfig {
  id: string;
  role: RoleId;
  difficulty: Difficulty;
  rounds: RoundKind[];
  mode: Mode;
  language: Language;
  resumeFileName: string | null;
}

export interface CodingProblemState {
  code: string;
  language: Language;
  hintsUsed: number;
  approachGiven: boolean;
  submitted: boolean;
  chat: ChatMessage[];
  followupChat: ChatMessage[];
  followupIndex: number;
  followupsAnswered: number;
}

export type CodingStage = "solve" | "review" | "result";

export interface FundamentalsResult {
  subject: string;
  topic: string;
  depthReached: number; // 0-4, levels answered well
  skipped: boolean;
}

export interface SessionState {
  config: SessionConfig;
  startedAt: number;
  roundStartedAt: Partial<Record<RoundKind, number>>;
  practiceMode: boolean;
  coding: {
    current: 0 | 1;
    stage: CodingStage;
    problems: [CodingProblemState, CodingProblemState];
  };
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

function emptyProblem(language: Language): CodingProblemState {
  return {
    code: "",
    language,
    hintsUsed: 0,
    approachGiven: false,
    submitted: false,
    chat: [],
    followupChat: [],
    followupIndex: 0,
    followupsAnswered: 0,
  };
}

export function createSession(config: Omit<SessionConfig, "id">, now = Date.now()): SessionState {
  return {
    config: { ...config, id: newId("mock") },
    startedAt: now,
    roundStartedAt: {},
    practiceMode: false,
    coding: {
      current: 0,
      stage: "solve",
      problems: [emptyProblem(config.language), emptyProblem(config.language)],
    },
    fundamentals: { subjectIndex: 0, level: 0, nudged: false, chat: [], results: [], finished: false },
    resume: { claimIndex: 0, step: 0, answered: 0, chat: [], finished: false },
  };
}

const KEY = (id: string) => `mockround.session.${id}`;

export function saveSession(s: SessionState): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.setItem(KEY(s.config.id), JSON.stringify(s));
}

export function loadSession(id: string): SessionState | null {
  if (typeof window === "undefined") return null;
  const raw = window.sessionStorage.getItem(KEY(id));
  if (!raw) return null;
  try {
    return JSON.parse(raw) as SessionState;
  } catch {
    return null;
  }
}
