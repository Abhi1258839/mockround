import { describe, expect, it } from "vitest";
import { MOCK_REVIEWS } from "@/lib/mock/problems";
import {
  explanationScore,
  fundamentalsScore,
  hintPenalty,
  overallScore,
  problemScore,
  roundOneResult,
} from "./scoring";

describe("hint penalty", () => {
  it("is 5 per hint, capped at 15", () => {
    expect(hintPenalty(0)).toBe(0);
    expect(hintPenalty(2)).toBe(10);
    expect(hintPenalty(5)).toBe(15);
  });
});

describe("problem score", () => {
  it("adds rubric parts and explanation, minus hints", () => {
    // problem 1 mock: 35 + 20 + 7 + 8 = 70
    expect(problemScore(MOCK_REVIEWS[0], 25, 0)).toBe(95);
    expect(problemScore(MOCK_REVIEWS[0], 25, 3)).toBe(80);
  });
  it("never goes below 0", () => {
    expect(problemScore({ ...MOCK_REVIEWS[1], correctness: { ...MOCK_REVIEWS[1].correctness, score: 0 }, efficiency: { ...MOCK_REVIEWS[1].efficiency, score: 0 }, edgeCases: { ...MOCK_REVIEWS[1].edgeCases, score: 0 }, codeQuality: { ...MOCK_REVIEWS[1].codeQuality, score: 0 } }, 0, 3)).toBe(0);
  });
  it("explanation is 5 for the approach plus 5 per follow-up, max 25", () => {
    expect(explanationScore(false, 0)).toBe(0);
    expect(explanationScore(true, 2)).toBe(15);
    expect(explanationScore(true, 9)).toBe(25);
  });
});

describe("round 1 cutoff", () => {
  it("clears with average at cutoff and one fully correct problem", () => {
    const r = roundOneResult([60, 60], [true, false], 60);
    expect(r.cleared).toBe(true);
    expect(r.fullyCorrectIndex).toBe(0);
  });
  it("fails when no problem is fully correct, even with a high average", () => {
    const r = roundOneResult([90, 90], [false, false], 60, [MOCK_REVIEWS[1], MOCK_REVIEWS[1]]);
    expect(r.cleared).toBe(false);
    expect(r.reasons[0]).toMatch(/fully correct/);
    expect(r.reasons).toHaveLength(2);
  });
  it("fails below the cutoff", () => {
    expect(roundOneResult([65, 70], [true, true], 70).cleared).toBe(false);
  });
  it("names an unsubmitted problem as a reason", () => {
    const r = roundOneResult([80, 0], [true, false], 60, [MOCK_REVIEWS[0], null]);
    expect(r.cleared).toBe(false);
    expect(r.reasons[0]).toMatch(/Problem 2 wasn't submitted/);
  });
});

describe("fundamentals and overall", () => {
  it("scores topics by depth reached; skipped topics score 0", () => {
    expect(
      fundamentalsScore([
        { subject: "DSA", topic: "x", depthReached: 4, skipped: false },
        { subject: "OS", topic: "y", depthReached: 2, skipped: false },
        { subject: "CN", topic: "z", depthReached: 3, skipped: true },
      ]),
    ).toBe(50);
  });
  it("weights 50/30/20 and renormalises over rounds taken", () => {
    expect(overallScore({ coding: 70, fundamentals: 64, resume: 74 })).toBe(69);
    expect(overallScore({ fundamentals: 60, resume: 80 })).toBe(68);
    expect(overallScore({})).toBe(0);
  });
});
