// Shared types for the frontend. In Phase 2 these will mirror the API's Pydantic models.

export type RoleId = "sde-intern" | "sde-ft" | "backend" | "data-ml" | "core-ece";
export type Difficulty = "standard" | "top";
export type RoundKind = "coding" | "fundamentals" | "resume";
export type Mode = "voice" | "text";
export type Language = "cpp" | "java" | "python" | "javascript";
export type Speaker = "ai" | "user";

export interface Role {
  id: RoleId;
  label: string;
}

export interface ChatMessage {
  id: string;
  speaker: Speaker;
  text: string;
}

// ---- Round 1: coding ----

export interface ProblemExample {
  input: string;
  output: string;
  explanation?: string;
}

export interface Problem {
  id: string;
  title: string;
  difficulty: "easy" | "medium" | "hard";
  pattern: string;
  statement: string[];
  examples: ProblemExample[];
  constraints: string[];
  starterCode: Record<Language, string>;
  approachQuestion: string;
  /** Scripted interviewer lines used while the student explains or codes. */
  interviewerLines: string[];
  hints: [string, string, string];
}

export interface RubricPart {
  score: number;
  max: number;
  reason: string;
}

export interface Trace {
  input: string;
  expected: string;
  predicted: string;
  match: boolean;
  note: string;
}

/** Shape matches the judge JSON in CLAUDE.md section 8.3 (explanation is added after follow-ups). */
export interface JudgeReview {
  traces: Trace[];
  correctness: RubricPart;
  efficiency: RubricPart & { time: string; space: string };
  edgeCases: RubricPart;
  codeQuality: RubricPart;
  bugs: { line: number; description: string }[];
  followups: string[];
  fullyCorrect: boolean;
  confidence: "high" | "medium" | "low";
}

// ---- Round 2: fundamentals ----

export interface DepthLevel {
  question: string;
  /** Scripted acknowledgement after a good answer at this level. */
  goodReply: string;
  nudge: string;
}

export interface FundamentalsTopic {
  subject: string;
  topic: string;
  levels: [DepthLevel, DepthLevel, DepthLevel, DepthLevel];
}

// ---- Round 3: resume ----

export const LADDER_STEPS = [
  "What",
  "Your part",
  "Why",
  "Trade-offs",
  "Scale",
  "Failure",
  "Check",
] as const;
export type LadderStep = (typeof LADDER_STEPS)[number];

export interface ResumeProject {
  id: string;
  name: string;
  summary: string;
  stack: string[];
}

export interface ResumeClaim {
  projectId: string;
  /** One question per ladder step, in order. */
  questions: [string, string, string, string, string, string, string];
}

export interface ParsedResume {
  fileName: string;
  uploadedDaysAgo: number;
  projects: ResumeProject[];
  skills: string[];
  experience: { org: string; title: string; period: string }[];
}

// ---- Home, progress, practice, experiences ----

export interface InterviewSummary {
  id: string;
  date: string;
  role: string;
  score: number;
  passed: boolean;
}

export interface WeakSpot {
  label: string;
  percent: number;
  href: string;
}

export interface Experience {
  id: string;
  company: string;
  role: string;
  month: string;
  onCampus: boolean;
  rounds: string;
  topics: string[];
}
