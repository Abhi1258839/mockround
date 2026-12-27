import { describe, expect, it } from "vitest";
import { fromSpeech, isInterruption, pauseNeeded, sentences, toSpeech, withoutEcho } from "./text";

describe("toSpeech", () => {
  it.each([
    ["Is it `O(n log n)`?", "Is it O of n log n?"],
    ["Up to 10^5, so O(n^2) is slow.", "Up to 10 to the power 5, so O of n squared is slow."],
    ["What if k = n - 1?", "What if k equals n minus 1?"],
    ["Return -1 if a[i] <= x.", "Return minus 1 if a at i is at most x."],
    ["Trace a = [1, 4, 2]", "Trace a equals 1, 4, 2"],
    ["Why a B+ tree in C++?", "Why a B plus tree in C plus plus?"],
    ["Which trade-offs did you make?", "Which trade-offs did you make?"],
    ["**Okay.** Use n * m cells.", "Okay. Use n times m cells."],
  ])("%s", (text, spoken) => expect(toSpeech(text)).toBe(spoken));
});

describe("fromSpeech", () => {
  it.each([
    ["it is big O of n log n", "it is O(n log n)"],
    ["Big O of log N time", "O(log n) time"],
    ["so o of n squared", "so O(n^2)"],
    ["that takes oh of end log end", "that takes O(n log n)"],
    ["order of n", "O(n)"],
    ["big o of login", "O(log n)"],
    ["big O of one", "O(1)"],
    ["big o of 2 to the power n", "O(2^n)"],
    ["BFS is big O of v plus e", "BFS is O(V + E)"],
    ["a b plus tree", "a B+ tree"],
    ["the order of the nodes", "the order of the nodes"],
    ["in order of name", "in order of name"],
  ])("%s", (heard, text) => expect(fromSpeech(heard)).toBe(text));
});

it("splits long lines into utterances without losing words", () => {
  const long = `${"word ".repeat(60)}end.`;
  expect(sentences("Okay. Next one: what is 3.5 times 2?")).toEqual(["Okay.", "Next one: what is 3.5 times 2?"]);
  expect(sentences(long).length).toBeGreaterThan(1);
  expect(sentences(long).join(" ")).toBe(long);
});

describe("talking over the interviewer", () => {
  const line = "Okay. Why would you choose a B plus tree rather than a hash index?";
  it("ignores the interviewer's own voice from the speakers", () => {
    expect(isInterruption("okay why would you choose a bee plus tree rather than", line)).toBe(false);
    expect(withoutEcho("why would you choose a B plus tree rather than a hash index", line)).toBe("");
  });
  it("notices the student and keeps only their words", () => {
    expect(isInterruption("okay why would because range queries need sorted keys", line)).toBe(true);
    expect(withoutEcho("okay why would because range queries need sorted keys", line)).toBe("because range queries need sorted keys");
    expect(isInterruption("wait", line)).toBe(true);
  });
  it("keeps ordinary words that happen to be in the question", () => {
    const q = "Why can you add j minus i in one step instead of counting pairs?";
    expect(withoutEcho("sorry can you repeat the question", q)).toBe("sorry can you repeat the question");
  });
  it("needs more than a stray word", () => expect(isInterruption("hmm yes", line)).toBe(false));
});

it("waits longer when the answer sounds unfinished", () => {
  expect(pauseNeeded("it's faster because", 2000)).toBe(4000);
  expect(pauseNeeded("it supports range queries", 2000)).toBe(2000);
});
