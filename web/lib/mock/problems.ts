import type { JudgeReview, Problem } from "@/lib/types";

// Phase 1 fake data. Problems are written in our own words (CLAUDE.md 8.1).

export const MOCK_PROBLEMS: [Problem, Problem] = [
  {
    id: "pair-with-gap",
    title: "Pair with gap",
    difficulty: "medium",
    pattern: "Arrays",
    statement: [
      "Given an array a and an integer target, return indices i < j such that a[i] + a[j] == target and j - i >= k.",
      "Return [-1, -1] if no such pair exists. If several pairs exist, return the one with the smallest j.",
    ],
    examples: [
      { input: "a = [1, 4, 2, 3], target = 5, k = 2", output: "[0, 3]", explanation: "a[0] + a[3] = 5 and 3 - 0 >= 2." },
      { input: "a = [2, 3], target = 5, k = 2", output: "[-1, -1]" },
    ],
    constraints: ["2 ≤ n ≤ 10^5", "1 ≤ k < n", "-10^9 ≤ a[i], target ≤ 10^9"],
    starterCode: {
      cpp: "vector<int> findPair(vector<int>& a, int target, int k) {\n    \n}\n",
      java: "int[] findPair(int[] a, int target, int k) {\n    \n}\n",
      python: "def find_pair(a: list[int], target: int, k: int) -> list[int]:\n    pass\n",
      javascript: "function findPair(a, target, k) {\n  \n}\n",
    },
    approachQuestion:
      "Before you code, walk me through your approach. How will you make sure the two indices are at least k apart?",
    interviewerLines: [
      "Good. What's the space cost of that?",
      "Okay. Go ahead and code it. Tell me if you change your plan.",
      "What happens on your first few iterations, before i reaches k?",
      "Noted. Keep going.",
    ],
    hints: [
      "Think about which earlier elements are allowed to pair with a[j].",
      "Only elements at index j - k or earlier are valid partners. Can you add them to a lookup structure one step late?",
      "Before checking a[j], insert a[j - k] into a hash map from value to index, then look up target - a[j].",
    ],
  },
  {
    id: "longest-k-repeat-window",
    title: "Longest window with limited repeats",
    difficulty: "medium",
    pattern: "Sliding window",
    statement: [
      "Given a string s and an integer k, return the length of the longest substring in which no character appears more than k times.",
    ],
    examples: [
      { input: 's = "aabbbc", k = 2', output: "4", explanation: '"aabb" has every character at most twice.' },
      { input: 's = "abc", k = 1', output: "3" },
    ],
    constraints: ["1 ≤ |s| ≤ 10^5", "s has lowercase English letters only", "1 ≤ k ≤ |s|"],
    starterCode: {
      cpp: "int longestWindow(string s, int k) {\n    \n}\n",
      java: "int longestWindow(String s, int k) {\n    \n}\n",
      python: "def longest_window(s: str, k: int) -> int:\n    pass\n",
      javascript: "function longestWindow(s, k) {\n  \n}\n",
    },
    approachQuestion: "Before you start, what's your plan, and what's its time complexity?",
    interviewerLines: [
      "When exactly do you shrink the window?",
      "Fine. Go ahead.",
      "How many times can the left pointer move in total?",
      "Okay.",
    ],
    hints: [
      "Keep a window and count characters inside it.",
      "When a count goes above k, move the left edge until it's back to k.",
      "Each index enters and leaves the window once, so the whole scan is O(n).",
    ],
  },
];

/** Fake judge output (CLAUDE.md 8.3), one per problem. Explanation is scored after follow-ups. */
export const MOCK_REVIEWS: [JudgeReview, JudgeReview] = [
  {
    traces: [
      { input: "[1,4,2,3], t=5, k=2", expected: "[0,3]", predicted: "[0,3]", match: true, note: "" },
      { input: "[2,3], t=5, k=2", expected: "[-1,-1]", predicted: "[-1,-1]", match: true, note: "" },
      { input: "[5,0,0,5], t=10, k=3", expected: "[0,3]", predicted: "[0,3]", match: true, note: "" },
      { input: "[-1,-1,-1], t=-2, k=1", expected: "[0,1]", predicted: "[0,1]", match: true, note: "Duplicates handled." },
      { input: "n = 10^5, no pair", expected: "[-1,-1]", predicted: "[-1,-1]", match: true, note: "" },
      { input: "[1,2], t=3, k=1", expected: "[0,1]", predicted: "[0,1]", match: true, note: "k = n - 1 boundary." },
    ],
    correctness: { score: 35, max: 35, reason: "Correct on all 6 tricky inputs, including k = n - 1." },
    efficiency: { score: 20, max: 20, time: "O(n)", space: "O(n)", reason: "O(n) time, O(n) space: optimal." },
    edgeCases: { score: 7, max: 10, reason: "Relies on n ≥ 2 from the constraints; no explicit guard." },
    codeQuality: { score: 8, max: 10, reason: "Clear. Rename `m` to `seen`." },
    bugs: [],
    followups: [
      "Walk me through what happens when k equals n - 1.",
      "Why insert a[j - k] before the lookup rather than after?",
      "What would change if the array were sorted? Could you use less space?",
      "How would you return all valid pairs instead of one?",
    ],
    fullyCorrect: true,
    confidence: "high",
  },
  {
    traces: [
      { input: '"aabbbc", k=2', expected: "4", predicted: "4", match: true, note: "" },
      { input: '"abc", k=1', expected: "3", predicted: "3", match: true, note: "" },
      { input: '"a", k=1', expected: "1", predicted: "1", match: true, note: "" },
      { input: '"aaaa", k=1', expected: "1", predicted: "0", match: false, note: "Window length taken before shrinking finishes." },
      { input: '"abab", k=4', expected: "4", predicted: "4", match: true, note: "" },
      { input: "|s| = 10^5, all 'z'", expected: "k", predicted: "k - 1", match: false, note: "Same off-by-one as above." },
    ],
    correctness: { score: 22, max: 35, reason: "Fails 2 of 6 tricky inputs: off-by-one when updating the best length." },
    efficiency: { score: 20, max: 20, time: "O(n)", space: "O(1)", reason: "Linear scan with a 26-letter count: optimal." },
    edgeCases: { score: 5, max: 10, reason: "All-same-character strings break the length update." },
    codeQuality: { score: 7, max: 10, reason: "Readable, but the while condition is hard to follow." },
    bugs: [{ line: 7, description: "best = max(best, r - l) should be r - l + 1 after the shrink loop." }],
    followups: [
      "Trace your code on \"aaaa\" with k = 1. What does it return?",
      "Why is the total work O(n) even though there's a loop inside a loop?",
      "How would you change this for Unicode strings?",
      "What if k could be different for each character?",
    ],
    fullyCorrect: false,
    confidence: "high",
  },
];
