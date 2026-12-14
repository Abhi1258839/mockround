import type { Experience, InterviewSummary, Role, WeakSpot } from "@/lib/types";

// Phase 1 fake data for Home, Progress, Practice, Experiences and the scorecard.

export const MOCK_USER = {
  name: "Priya",
  initial: "P",
  placementSeasonInDays: 23,
};

export const ROLES: Role[] = [
  { id: "sde-intern", label: "SDE intern" },
  { id: "sde-ft", label: "SDE full-time" },
  { id: "backend", label: "Backend" },
  { id: "data-ml", label: "Data / ML" },
  { id: "core-ece", label: "Core ECE" },
];

export const ROUND_MINUTES = { coding: 45, fundamentals: 15, resume: 10 } as const;

export const CUTOFFS = { standard: 60, top: 70 } as const;

export const MOCK_READINESS = {
  overall: 68,
  coding: 72,
  fundamentals: 61,
  resume: 70,
  trend: "Up 9 points in your last 3 mocks",
};

export const MOCK_WEAK_SPOTS: WeakSpot[] = [
  { label: "DBMS: indexing", percent: 42, href: "/practice" },
  { label: "Graphs: BFS/DFS variants", percent: 48, href: "/practice" },
  { label: "Explaining complexity", percent: 50, href: "/practice" },
];

export const MOCK_RECENT: InterviewSummary[] = [
  { id: "s3", date: "12 Dec", role: "SDE intern", score: 71, passed: true },
  { id: "s2", date: "09 Dec", role: "SDE intern", score: 58, passed: false },
  { id: "s1", date: "05 Dec", role: "Backend", score: 62, passed: true },
];

export const MOCK_BATCH_INSIGHT = {
  mostMissed: "When does an index slow a query down?",
  interviewsThisWeek: 142,
};

export const MOCK_PROGRESS = {
  overallByInterview: [52, 60, 61, 70, 69, 78],
  byArea: [
    { label: "Coding", from: 58, to: 72 },
    { label: "Fundamentals", from: 49, to: 64 },
    { label: "Resume", from: 60, to: 74 },
  ],
  habits: [
    { label: "Filler words", from: 52, to: 31 },
    { label: "Hints used per problem", from: 1.5, to: 0.5 },
  ],
  batchRank: "Top 22% of SDE-intern mocks this month",
};

export const MOCK_PRACTICE = {
  patterns: [
    { label: "Arrays & hashing", done: 12, total: 40 },
    { label: "Two pointers", done: 6, total: 25 },
    { label: "Sliding window", done: 3, total: 20 },
    { label: "Trees", done: 4, total: 30 },
    { label: "Graphs", done: 2, total: 25 },
    { label: "Dynamic programming", done: 1, total: 30 },
  ],
  subjects: [
    { label: "DBMS", percent: 61 },
    { label: "OS", percent: 48 },
    { label: "CN", percent: 30 },
    { label: "OOP", percent: 76 },
    { label: "DSA", percent: 66 },
  ],
};

export const MOCK_EXPERIENCES: Experience[] = [
  {
    id: "e1",
    company: "Amazon",
    role: "SDE intern",
    month: "Aug 2026",
    onCampus: true,
    rounds: "OA → 2 technical → no HR",
    topics: ["sliding window", "BFS on grid", "\"tell me about a conflict\""],
  },
  {
    id: "e2",
    company: "Flipkart",
    role: "SDE intern",
    month: "Jul 2026",
    onCampus: true,
    rounds: "OA → 1 technical → 1 managerial",
    topics: ["heaps", "DBMS indexing", "project deep-dive"],
  },
];

/** Static parts of the fake scorecard. Round scores come from the session. */
export const MOCK_SCORECARD_TEXT = {
  strengths: [
    "Found the optimal approach for problem 1 without hints",
    "Clear explanation of trade-offs in your Study Copilot project",
  ],
  fixes: [
    { text: "Off-by-one errors at array boundaries (2 of 2 problems)", href: "/practice" },
    { text: "DBMS: when indexes hurt writes", href: "/practice" },
    { text: "You said \"basically\" 31 times; pause instead", href: "/practice" },
  ],
  moments: [
    { time: "12:40", text: "Got stuck on complexity of the inner loop" },
    { time: "48:05", text: "Strong answer on B+ trees" },
  ],
};
