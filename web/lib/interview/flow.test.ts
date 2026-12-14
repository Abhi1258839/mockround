import { describe, expect, it } from "vitest";
import { firstPath, formatClock, nextRound, pathAfter, roundNumber } from "./flow";

describe("round flow", () => {
  it("follows coding → fundamentals → resume regardless of selection order", () => {
    expect(nextRound(["resume", "coding", "fundamentals"], "coding")).toBe("fundamentals");
    expect(nextRound(["coding", "fundamentals", "resume"], "resume")).toBeNull();
  });
  it("skips rounds that were not selected", () => {
    expect(nextRound(["coding", "resume"], "coding")).toBe("resume");
    expect(roundNumber(["fundamentals", "resume"], "resume")).toBe(2);
    expect(firstPath("s1", ["resume"])).toBe("/interview/s1/resume");
    expect(pathAfter("s1", ["coding"], "coding")).toBe("/interview/s1/scorecard");
  });
  it("formats the countdown as mm:ss", () => {
    expect(formatClock(45 * 60_000)).toBe("45:00");
    expect(formatClock(61_500)).toBe("01:02");
    expect(formatClock(-5)).toBe("00:00");
  });
});
