// Typed client for the FastAPI backend (CLAUDE.md section 7).
// Every call sends the user's Supabase access token; the API verifies it.

import { supabaseBrowser } from "@/lib/supabase/client";
import type { TurnTiming } from "@/lib/voice/conversation";
import type {
  ChatReply,
  CollegeOption,
  Experience,
  HintRequestResult,
  HomeView,
  JudgeReview,
  Language,
  Mode,
  Difficulty,
  NewExperience,
  NextRequest,
  PatternProgress,
  Profile,
  ResumeContent,
  ProgressView,
  ResumeInfo,
  Role,
  RoundKind,
  ScorecardView,
  SessionView,
  SubjectProgress,
  TalkAction,
} from "@/lib/types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function token(): Promise<string | null> {
  const { data } = await supabaseBrowser().auth.getSession();
  return data.session?.access_token ?? null;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const t = await token();
  if (t) headers.Authorization = `Bearer ${t}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { method, headers, body: payload });
  } catch {
    // Render's free plan sleeps when idle; the first request can take up to a minute.
    throw new ApiError(0, "Can't reach the MockRound server. It may be waking up; try again in a minute.");
  }
  if (res.status === 401 && typeof window !== "undefined") {
    // A full reload to the login page; this module runs outside React, so there's no router here.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.href = `/login?next=${encodeURIComponent(window.location.pathname)}`;
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      // not JSON
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as T;
}

export interface CreateSession {
  role: string;
  difficulty: Difficulty;
  rounds: RoundKind[];
  mode: Mode;
  language: Language;
}

export const api = {
  roles: () => request<Role[]>("GET", "/roles"),
  home: () => request<HomeView>("GET", "/home"),
  progress: () => request<ProgressView>("GET", "/progress"),
  practicePatterns: () => request<PatternProgress[]>("GET", "/practice/patterns"),
  practiceTopics: () => request<SubjectProgress[]>("GET", "/practice/topics"),
  experiences: () => request<Experience[]>("GET", "/experiences"),
  addExperience: (e: NewExperience) => request<Experience>("POST", "/experiences", e),

  latestResume: () => request<ResumeInfo | null>("GET", "/resumes/latest"),
  uploadResume: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<ResumeInfo>("POST", "/resumes", form);
  },

  saveResume: (id: string, content: ResumeContent) => request<ResumeInfo>("PUT", `/resumes/${id}`, content),
  parseResumeAgain: (id: string) => request<ResumeInfo>("POST", `/resumes/${id}/parse`),
  colleges: () => request<CollegeOption[]>("GET", "/profile/colleges"),
  profile: () => request<Profile>("GET", "/profile"),
  saveProfile: (p: Profile) => request<Profile>("PUT", "/profile", p),

  createSession: (body: CreateSession) => request<SessionView>("POST", "/sessions", body),
  session: (id: string) => request<SessionView>("GET", `/sessions/${id}`),
  hint: (id: string, problemIndex: number) =>
    request<HintRequestResult>("POST", `/sessions/${id}/hint`, { problemIndex }),
  submit: (id: string, body: { problemIndex: number; language: Language; code: string; approachGiven: boolean }) =>
    request<JudgeReview>("POST", `/sessions/${id}/submit`, body),
  chat: (id: string, body: { problemIndex: number; text: string; code?: string; language?: Language }) =>
    request<ChatReply>("POST", `/sessions/${id}/chat`, body),
  next: (id: string, body: NextRequest = {}) => request<SessionView>("POST", `/sessions/${id}/next`, body),
  talk: (id: string, action: TalkAction, text = "") =>
    request<SessionView>("POST", `/sessions/${id}/talk`, { action, text }),
  voiceTiming: (id: string, timing: TurnTiming) => request<{ ok: boolean }>("POST", `/sessions/${id}/voice-timing`, timing),
  scorecard: (id: string) => request<ScorecardView>("GET", `/sessions/${id}/scorecard`),
};
