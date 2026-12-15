// Shared types for the frontend. API types mirror the Pydantic models in api/app/schemas.py
// (the API sends camelCase JSON).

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
  explanation?: string | null;
}

/** What the browser may see of a problem variant (no reference solution, tricky inputs or hints). */
export interface Problem {
  id: string;
  title: string;
  difficulty: "easy" | "medium" | "hard";
  pattern: string;
  statement: string[];
  examples: ProblemExample[];
  constraints: string[];
  starterCode: Partial<Record<Language, string>>;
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

/** Judge output, CLAUDE.md section 8.3. `placeholder` is true when the server has no AI key set. */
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
  placeholder?: boolean;
  approachSummary?: string;
  approachScore?: number | null;
  approachReason?: string;
}

export interface CodingProblemView {
  index: number;
  problem: Problem;
  hintsUsed: number;
  hints: string[];
  submitted: boolean;
  code: string | null;
  review: JudgeReview | null;
  explanation: number | null;
  score: number | null;
  fullyCorrect: boolean | null;
  /** The live twist is still being written and checked. */
  preparing?: boolean;
  /** Each follow-up answer as judged by the AI (0-10). */
  assessments?: Assessment[];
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

export type CodingStage = "solve" | "review" | "result";

export interface CodingView {
  current: number;
  stage: CodingStage;
  startedAt: string | null;
  problems: CodingProblemView[];
  result: RoundOneResult | null;
}

// ---- Round 2: fundamentals ----

export interface DepthLevel {
  question: string;
  /** Short acknowledgement after a good answer at this level. */
  goodReply: string;
  nudge: string;
}

export interface FundamentalsTopic {
  subject: string;
  topic: string;
  levels: DepthLevel[];
}

export interface FundamentalsView {
  startedAt: string | null;
  topics: FundamentalsTopic[];
  score: number | null;
}

export interface FundamentalsResult {
  subject: string;
  topic: string;
  depthReached: number; // 0-4, levels answered well
  skipped: boolean;
}

// ---- Round 3: resume ----

export const LADDER_STEPS = ["What", "Your part", "Why", "Trade-offs", "Scale", "Failure", "Check"] as const;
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
  questions: string[];
}

export interface ParsedResume {
  fileName: string;
  uploadedDaysAgo: number;
  projects: ResumeProject[];
  skills: string[];
  experience: { org: string; title: string; period: string }[];
}

export interface ResumeRoundView {
  startedAt: string | null;
  resume: ParsedResume;
  isSample: boolean;
  claims: ResumeClaim[];
  score: number | null;
}

export interface ResumeInfo {
  id: string;
  fileName: string;
  uploadedDaysAgo: number;
  parsed: boolean;
}

// ---- Sessions ----

export interface SessionView {
  id: string;
  role: RoleId;
  roleLabel: string;
  difficulty: Difficulty;
  mode: Mode;
  language: Language;
  rounds: RoundKind[];
  status: "active" | "completed" | "abandoned";
  practiceMode: boolean;
  startedAt: string;
  cutoff: number;
  currentRound: RoundKind | null;
  coding: CodingView | null;
  fundamentals: FundamentalsView | null;
  resume: ResumeRoundView | null;
}

export interface NextRequest {
  followupsAnswered?: number;
  fundamentals?: FundamentalsResult[];
  resumeAnswered?: number;
  finishRound?: boolean;
  endInterview?: boolean;
}

export interface ScorecardView {
  sessionId: string;
  status: "ready" | "pending";
  date: string;
  roleLabel: string;
  difficulty: Difficulty;
  overall: number | null;
  verdict: string | null;
  perRound: Partial<Record<RoundKind, { score: number; passed: boolean | null }>>;
  strengths: string[];
  fixes: { text: string; href: string }[];
  moments: { time: string; text: string }[];
  practiceMode: boolean;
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

export interface HomeView {
  user: { name: string; initial: string };
  placementSeasonInDays: number | null;
  readiness: {
    overall: number;
    coding: number | null;
    fundamentals: number | null;
    resume: number | null;
    trend: string | null;
  } | null;
  weakSpots: WeakSpot[];
  recent: InterviewSummary[];
  batch: { mostMissed: string | null; interviewsThisWeek: number };
  defaultRole: RoleId;
  defaultRoleLabel: string;
}

export interface FromTo {
  label: string;
  from: number;
  to: number;
}

export interface ProgressView {
  overallByInterview: number[];
  byArea: FromTo[];
  habits: FromTo[];
  batchRank: string | null;
}

export interface PatternProgress {
  label: string;
  done: number;
  total: number;
}

export interface SubjectProgress {
  label: string;
  percent: number;
}

export interface Experience {
  id: string;
  company: string;
  role: string;
  month: string;
  onCampus: boolean;
  rounds: string;
  topics: string[];
  approved: boolean;
}

export interface NewExperience {
  company: string;
  role: string;
  month: string; // YYYY-MM
  onCampus: boolean;
  rounds: string;
  topics: string[];
}

export interface HintRequestResult {
  hint: string;
  hintsUsed: number;
}

export interface Assessment {
  question: string;
  score: number;
  verdict: "correct" | "partial" | "wrong" | "no_answer";
  note: string;
}

export interface ChatReply {
  reply: string;
  followupIndex: number;
  followupsDone: boolean;
  assessment: Assessment | null;
  explanation: number | null;
  score: number | null;
}
