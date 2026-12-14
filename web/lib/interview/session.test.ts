import { describe, expect, it } from "vitest";
import { createSession } from "./session";
import { codingRoundResult } from "./coding";
import { isGoodAnswer } from "./fundamentals";

describe("session", () => {
  const s = createSession({
    role: "sde-intern",
    difficulty: "standard",
    rounds: ["coding", "fundamentals", "resume"],
    mode: "text",
    language: "cpp",
    resumeFileName: null,
  });

  it("starts on problem 1 in the solve stage with no hints used", () => {
    expect(s.coding.current).toBe(0);
    expect(s.coding.stage).toBe("solve");
    expect(s.coding.problems.map((p) => p.hintsUsed)).toEqual([0, 0]);
    expect(s.config.id).toMatch(/^mock_/);
  });

  it("an untouched coding round scores 0 and is not cleared", () => {
    const r = codingRoundResult(s, 60);
    expect(r.scores).toEqual([0, 0]);
    expect(r.cleared).toBe(false);
  });

  it("clears with a full run: approach + all follow-ups on both problems, no hints", () => {
    const done = {
      ...s,
      coding: {
        ...s.coding,
        problems: s.coding.problems.map((p) => ({ ...p, submitted: true, approachGiven: true, followupsAnswered: 4 })) as typeof s.coding.problems,
      },
    };
    const r = codingRoundResult(done, 60);
    expect(r.scores).toEqual([95, 79]);
    expect(r.cleared).toBe(true);
  });

  it("fake fundamentals judge treats 8+ words as a good answer", () => {
    expect(isGoodAnswer("a b c")).toBe(false);
    expect(isGoodAnswer("an index is a structure that speeds up lookups")).toBe(true);
  });
});
