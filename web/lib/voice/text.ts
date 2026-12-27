// Text rules for voice mode. Pure functions, unit tested in text.test.ts.

/** What the interviewer's line should sound like: symbols a voice would skip or garble become words. */
export function toSpeech(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/[`*#]/g, (c, at: number, all: string) => (c === "*" && /[\w)]\s*$/.test(all.slice(0, at)) && /^\s*[\w(]/.test(all.slice(at + 1)) ? " times " : ""))
    .replace(/\bO\(([^()]*(?:\([^()]*\)[^()]*)*)\)/g, "O of $1")
    .replace(/\bC\+\+/g, "C plus plus")
    .replace(/\bB\+/g, "B plus")
    .replace(/(\w)\s*\^\s*2\b/g, "$1 squared")
    .replace(/(\w)\s*\^\s*3\b/g, "$1 cubed")
    .replace(/(\w)\s*\^\s*(\w+)/g, "$1 to the power $2")
    .replace(/(\w)\[([^\][]+)\]/g, "$1 at $2")
    .replace(/[[\]{}]/g, " ")
    .replace(/<=|≤/g, " is at most ")
    .replace(/>=|≥/g, " is at least ")
    .replace(/!=|≠/g, " is not equal to ")
    .replace(/->|→|=>/g, " gives ")
    .replace(/={1,3}/g, " equals ")
    .replace(/(^|[\s(,])[-−](\d)/g, "$1minus $2")
    .replace(/(\w)\s[-−]\s(?=\w)/g, "$1 minus ")
    .replace(/(\w)\s*\+\s*(?=\w)/g, "$1 plus ")
    .replace(/\s<\s/g, " is less than ")
    .replace(/\s>\s/g, " is greater than ")
    .replace(/_/g, " ")
    .replace(/\s+/g, " ")
    .replace(/\s+([,.!?;:])/g, "$1")
    .trim();
}

/** One utterance per sentence: speech starts sooner, and Chrome cuts off very long utterances. */
export function sentences(text: string, max = 180): string[] {
  const out: string[] = [];
  for (const s of text.split(/(?<=[.!?])\s+/)) {
    let rest = s.trim();
    while (rest.length > max) {
      const comma = rest.lastIndexOf(", ", max);
      const space = rest.lastIndexOf(" ", max);
      const cut = comma > 40 ? comma + 1 : space > 0 ? space : max;
      out.push(rest.slice(0, cut).trim());
      rest = rest.slice(cut).trim();
    }
    if (rest) out.push(rest);
  }
  return out;
}

const N = "(?:n|end|an|en)";
const LOG_N = `(?:log(?: of)? ${N}|login|logn)`;
const COST: [RegExp, string][] = [
  [new RegExp(`^${N} ?(?:times )?${LOG_N}$`), "n log n"],
  [new RegExp(`^${LOG_N}$`), "log n"],
  [new RegExp(`^${N} (?:squared?|to the power (?:of )?(?:2|two))$`), "n^2"],
  [new RegExp(`^${N} (?:cubed?|to the power (?:of )?(?:3|three))$`), "n^3"],
  [new RegExp(`^(?:2|two) to the (?:power (?:of )?)?${N}$`), "2^n"],
  [/^(?:m plus n|m \+ n)$/, "m + n"],
  [/^(?:n plus m|n \+ m)$/, "n + m"],
  [/^(?:n plus k|n \+ k)$/, "n + k"],
  [/^(?:v plus e|v \+ e)$/, "V + E"],
  [/^(?:1|one)$/, "1"],
  [new RegExp(`^${N}$`), "n"],
];
const COST_WORDS =
  `${N} ?(?:times )?${LOG_N}|${LOG_N}|${N} (?:squared?|cubed?)|${N} to the power (?:of )?(?:2|two|3|three)|` +
  `(?:2|two) to the (?:power (?:of )?)?${N}|[mnv] (?:plus|\\+) [nmke]|1|one|${N}`;
const SPOKEN_COST = new RegExp(`\\b(?:big (?:o|oh)(?: of)?|(?:o|oh) of|order of) (${COST_WORDS})\\b`, "gi");

/** Speech recognition writes "big o of n log n"; the interviewer's rules look for "O(n log n)". */
export function fromSpeech(text: string): string {
  return text
    .replace(SPOKEN_COST, (whole, cost: string) => {
      const c = cost.toLowerCase();
      const hit = COST.find(([re]) => re.test(c));
      return hit ? `O(${hit[1]})` : whole;
    })
    .replace(/\bb[ -]?plus trees?\b/gi, (m) => (/s$/i.test(m) ? "B+ trees" : "B+ tree"))
    .replace(/\bc plus plus\b/gi, "C++")
    .replace(/\s+/g, " ")
    .trim();
}

export function words(text: string): string[] {
  return text.toLowerCase().match(/[a-z0-9]+/g) ?? [];
}

/** Close enough to be the same word misheard: equal, or the same first letters. */
function alike(a: string, b: string): boolean {
  return a === b || (a.length > 4 && b.length > 4 && a.slice(0, 4) === b.slice(0, 4));
}

/**
 * On laptop speakers the mic also hears the interviewer. Drops the start of `heard` that follows
 * what the interviewer was saying and returns only the student's own words.
 */
export function withoutEcho(heard: string, spoken: string): string {
  const parts = heard.split(/\s+/).filter(Boolean);
  const line = words(spoken);
  let at = -1; // position in the interviewer's line; -1 = not found yet
  let hits = 0;
  let cut = 0;
  parts.forEach((part, i) => {
    const w = words(part)[0];
    if (w === undefined) return;
    const from = at < 0 ? 0 : at + 1;
    const to = at < 0 ? line.length : Math.min(line.length, at + 5);
    for (let k = from; k < to; k++) {
      if (alike(line[k], w)) {
        at = k;
        hits++;
        // One or two shared words ("can you") prove nothing unless there's nothing else.
        if (hits === i + 1 || (hits >= 3 && hits / (i + 1) >= 0.7)) cut = i + 1;
        break;
      }
    }
  });
  return parts.slice(cut).join(" ");
}

const STOP_WORDS = new Set(["wait", "stop", "sorry", "pause", "hold"]);

/** Is the student talking over the interviewer, or is the mic only hearing the interviewer? */
export function isInterruption(heard: string, spoken: string): boolean {
  const own = words(withoutEcho(heard, spoken));
  const line = words(spoken);
  const fresh = own.filter((w) => !line.some((l) => alike(l, w)));
  if (own.length <= 3 && fresh.some((w) => STOP_WORDS.has(w))) return true;
  return fresh.length >= 3 && fresh.length / own.length >= 0.5;
}

// An answer ending on one of these isn't finished: the student is looking for the next word.
const UNFINISHED = new Set(
  (
    "a an the and or but so because since if when while that which where then than as like is are was were be of to in on for " +
    "with from by at into it's its i we they you my our um uh hmm er basically actually means also using use called"
  ).split(" "),
);

/** How long to wait in silence before taking the answer as finished. */
export function pauseNeeded(text: string, base: number): number {
  const last = text.toLowerCase().match(/[a-z0-9']+(?=[^a-z0-9']*$)/)?.[0];
  return last !== undefined && UNFINISHED.has(last) ? base + 2000 : base;
}
