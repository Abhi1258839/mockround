import type { ParsedResume, ResumeClaim } from "@/lib/types";

// Phase 1 fake data: a parsed resume (CLAUDE.md section 10) and scripted ladder questions.

export const MOCK_RESUME: ParsedResume = {
  fileName: "Priya_Resume.pdf",
  uploadedDaysAgo: 3,
  projects: [
    {
      id: "study-copilot",
      name: "Study Copilot",
      summary: "RAG app with pgvector, FastAPI, Redis cache",
      stack: ["Python", "FastAPI", "pgvector", "Redis"],
    },
    {
      id: "campus-eats",
      name: "Campus Eats",
      summary: "Food ordering app for the hostel canteen, 600 daily users",
      stack: ["React", "Node.js", "MongoDB"],
    },
  ],
  skills: ["C++", "Python", "React", "Redis", "Docker"],
  experience: [{ org: "Open-source contributor", title: "Docs and bug fixes", period: "2025" }],
};

export const MOCK_CLAIMS: ResumeClaim[] = [
  {
    projectId: "study-copilot",
    questions: [
      "Tell me about Study Copilot. What does it do?",
      "Which parts did you build yourself?",
      "Why did you choose pgvector?",
      "What did choosing pgvector cost you compared with a dedicated vector database?",
      "What breaks first if you have 10 times the documents and users?",
      "What went wrong while you were building it?",
      "Quick check on Redis: what eviction policy did you use for the cache, and why?",
    ],
  },
  {
    projectId: "campus-eats",
    questions: [
      "Tell me about Campus Eats.",
      "What was your part in it?",
      "Why MongoDB rather than a relational database?",
      "What did that choice make harder?",
      "Lunch rush triples the orders. What breaks first?",
      "Tell me about a bug that reached users.",
      "Quick check on React: when does a component re-render?",
    ],
  },
];
