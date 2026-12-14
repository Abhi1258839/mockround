import { describe, expect, it } from "vitest";
import { createLocal, fundamentalsResultsSoFar } from "./session";
import { explanationEstimate, hintPenalty, isGoodAnswer } from "./display";

describe("local interview state", () => {
  it("starts empty with one slot per problem", () => {
    const s = createLocal("python", 2);
    expect(s.coding.problems).toHaveLength(2);
    expect(s.coding.problems[0].language).toBe("python");
    expect(s.fundamentals.results).toEqual([]);
  });
  it("includes the topic in progress when a round ends mid-topic", () => {
    const s = createLocal("cpp");
    const topics = [
      { subject: "DSA", topic: "Hashing" },
      { subject: "OS", topic: "Threads" },
    ];
    const f = {
      ...s.fundamentals,
      subjectIndex: 1,
      level: 2,
      chat: [{ id: "1", speaker: "ai" as const, text: "q" }],
      results: [{ subject: "DSA", topic: "Hashing", depthReached: 4, skipped: false }],
    };
    expect(fundamentalsResultsSoFar(f, topics).map((r) => r.depthReached)).toEqual([4, 2]);
    expect(fundamentalsResultsSoFar({ ...f, finished: true }, topics)).toHaveLength(1);
  });
});

describe("display helpers mirror the server rules", () => {
  it("hint penalty and explanation estimate", () => {
    expect(hintPenalty(5)).toBe(15);
    expect(explanationEstimate(true, 2)).toBe(15);
    expect(explanationEstimate(true, 9)).toBe(25);
  });
  it("counts 8+ word answers as good", () => {
    expect(isGoodAnswer("too short")).toBe(false);
    expect(isGoodAnswer("a b c d e f g h")).toBe(true);
  });
});
