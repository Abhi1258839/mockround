import { describe, expect, it } from "vitest";
import { currentPath, firstPath, formatClock, nextRound, pathAfter, roundNumber, toMillis } from "./flow";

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
  it("sends finished interviews to the scorecard", () => {
    expect(currentPath("s1", "active", "fundamentals")).toBe("/interview/s1/fundamentals");
    expect(currentPath("s1", "completed", null)).toBe("/interview/s1/scorecard");
    expect(currentPath("s1", "active", null)).toBe("/interview/s1/scorecard");
  });
  it("formats the countdown as mm:ss", () => {
    expect(formatClock(45 * 60_000)).toBe("45:00");
    expect(formatClock(61_500)).toBe("01:02");
    expect(formatClock(-5)).toBe("00:00");
  });
  it("reads server timestamps", () => {
    expect(toMillis("2026-12-14T10:00:00Z")).toBe(Date.UTC(2026, 11, 14, 10));
    expect(toMillis(null)).toBeUndefined();
  });
});
