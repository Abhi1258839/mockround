import type { ListenProblem, Listener, Segment } from "./listener";
import type { Meter } from "./meter";
import type { Speaker } from "./speaker";
import { fromSpeech, isInterruption, pauseNeeded, toSpeech, withoutEcho } from "./text";

// Who is talking right now. No React and no browser APIs here, so it is tested with fakes
// (conversation.test.ts).

export type Phase =
  | "speaking" // the interviewer
  | "thinking" // waiting for the server
  | "listening"
  | "muted" // mic off
  | "blocked"; // the browser wants a click before it plays sound

/** Milliseconds from the student's last word to the interviewer's first. */
export interface TurnTiming {
  pauseMs: number; // silence we waited to be sure they had finished
  replyMs: number; // server and AI
  voiceMs: number; // until sound came out
  totalMs: number;
}

export interface VoiceState {
  phase: Phase;
  draft: string;
  level: number; // mic, 0 to 1
  /** 0 to 1 while a pause is being counted; the answer is sent at 1. */
  ending: number;
  /** The draft is an answer that didn't reach the server. It waits for the student to send it. */
  unsent: boolean;
  problem: ListenProblem | null;
  /** Nothing heard for a while. */
  quiet: boolean;
  lastTiming: TurnTiming | null;
}

export interface VoiceDeps {
  listener: Listener;
  speaker: Speaker;
  meter: Meter;
  pauseMs: number;
  /** Resolves false if the answer didn't reach the server; it is then kept. */
  onSend: (text: string) => Promise<boolean | void> | void;
  onChange: (state: VoiceState) => void;
  onTiming?: (timing: TurnTiming) => void;
}

const TICK_MS = 100;
const SETTLE_MS = 500; // the recogniser runs a little behind the voice
const LAG_MS = 800; // how much earlier than its words a voice can have stopped; guards against a too-quiet mic
const NOISE_EXTRA_MS = 1500; // constant noise can look like a voice; then only new words count
const QUIET_MS = 20_000;
const FILLER_AFTER_MS = 3500;
const FILLERS = ["One moment.", "Give me a second.", "Let me think about that."];

export class VoiceConversation {
  private state: VoiceState = {
    phase: "muted",
    draft: "",
    level: 0,
    ending: 0,
    unsent: false,
    problem: null,
    quiet: false,
    lastTiming: null,
  };
  private mic = false;
  private sound = true;
  private waiting = false;
  private open = false; // the interview accepts an answer now
  private speaking = false;
  private blocked = false;
  private line = ""; // what the interviewer says or said last, as spoken
  private segments = new Map<number, { text: string; overlap: boolean }>();
  private floor = 0; // older segments belong to an earlier turn
  private newest = 0;
  private kept = ""; // an answer that couldn't be sent
  private lastWordsAt = 0;
  private since = Date.now(); // when the student's turn began
  private sent: { lastWordAt: number; at: number; repliedAt: number } | null = null;
  private fillers = 0;
  private fillerDue = 0;
  private timer: ReturnType<typeof setInterval> | undefined;

  constructor(private deps: VoiceDeps) {
    deps.listener.onSegments = (s) => this.heard(s);
    deps.listener.onProblem = (problem) => {
      this.mic = false;
      deps.meter.stop();
      this.publish({ problem });
    };
  }

  start(): void {
    this.timer ??= setInterval(() => this.tick(), TICK_MS);
  }

  stop(): void {
    clearInterval(this.timer);
    this.timer = undefined;
    this.setMic(false);
    this.deps.speaker.cancel();
    this.speaking = false;
  }

  setMic(on: boolean): void {
    if (on === this.mic) return;
    this.mic = on;
    if (on) {
      this.since = Date.now();
      this.publish({ problem: null });
      this.deps.listener.start();
      // Without levels voice mode still works; the recogniser reports a refused mic itself.
      this.deps.meter.start().catch(() => undefined);
    } else {
      this.deps.listener.stop();
      this.deps.meter.stop();
      this.publish({ level: 0, ending: 0 });
    }
  }

  setSound(on: boolean): void {
    this.sound = on;
    if (!on) this.hush();
  }

  /** `waiting`: the server is working on a reply. `open`: an answer can be sent. */
  setTurn(waiting: boolean, open: boolean): void {
    if (this.waiting && !waiting) this.since = Date.now();
    this.waiting = waiting;
    this.open = open;
    if (!waiting) this.fillerDue = 0;
    this.publish();
  }

  /** The interviewer's next line. `onHeard` runs once it has been read out or interrupted. */
  say(text: string, onHeard: () => void = () => undefined): void {
    this.forget();
    this.fillerDue = 0;
    if (this.sent) this.sent.repliedAt = Date.now();
    if (!this.sound) {
      this.sent = null;
      this.since = Date.now();
      onHeard();
      return;
    }
    this.line = toSpeech(text);
    this.play(onHeard, () => this.measured());
  }

  /** The student clicked, so the browser allows sound now. */
  replay(): void {
    if (!this.line) return;
    this.play(() => undefined, () => undefined);
  }

  /** Stop the interviewer mid-sentence and listen. */
  hush(): void {
    if (!this.speaking && !this.blocked) return;
    this.deps.speaker.cancel();
    this.finished();
    this.heardOut();
  }

  sendNow(): void {
    const text = this.draft();
    if (!text || !this.open || this.waiting) return;
    this.hush();
    const at = Date.now();
    // Words show up after they're said, so anything louder since then was only noise.
    const lastWordAt = Math.min(this.lastVoiceAt() || at, this.lastWordsAt || at);
    this.sent = { lastWordAt, at, repliedAt: 0 };
    this.fillerDue = at + FILLER_AFTER_MS;
    this.waiting = true; // until setTurn says otherwise: never send twice
    this.forget();
    this.deps.listener.restart();
    this.publish({ quiet: false });
    void Promise.resolve(this.deps.onSend(text)).then((ok) => {
      if (ok !== false) return;
      this.kept = text;
      this.sent = null;
      this.waiting = false;
      this.fillerDue = 0;
      this.publish();
    });
  }

  /** Hand the unfinished answer over (to the text box) and forget it. */
  takeDraft(): string {
    const text = this.draft();
    this.forget();
    this.publish();
    return text;
  }

  private heardOut: () => void = () => undefined;

  private play(onHeard: () => void, onStart: () => void): void {
    this.speaking = true;
    this.blocked = false;
    this.heardOut = onHeard;
    this.publish({ quiet: false });
    this.deps.speaker.speak(this.line, {
      onStart,
      onEnd: () => {
        this.finished();
        onHeard();
      },
      onBlocked: () => {
        this.finished();
        this.blocked = true;
        this.sent = null;
        this.publish();
      },
    });
  }

  private finished(): void {
    this.speaking = false;
    this.blocked = false;
    this.since = Date.now();
    this.publish();
  }

  private measured(): void {
    const s = this.sent;
    this.sent = null;
    if (!s) return;
    const now = Date.now();
    const timing = {
      pauseMs: s.at - s.lastWordAt,
      replyMs: s.repliedAt - s.at,
      voiceMs: now - s.repliedAt,
      totalMs: now - s.lastWordAt,
    };
    this.publish({ lastTiming: timing });
    this.deps.onTiming?.(timing);
  }

  private heard(segments: Segment[]): void {
    if (!this.mic) return;
    let changed = false;
    for (const s of segments) {
      if (s.key > this.newest) this.newest = s.key;
      if (s.key <= this.floor) continue;
      if (this.waiting && !this.speaking) {
        this.floor = s.key; // said while the interviewer was thinking: not part of the next answer
        continue;
      }
      const old = this.segments.get(s.key);
      if (old?.text === s.text) continue;
      this.segments.set(s.key, { text: s.text, overlap: old?.overlap ?? this.speaking });
      changed = true;
    }
    if (!changed) return;
    this.lastWordsAt = Date.now();
    if (this.speaking) {
      const over = [...this.segments.values()].map((s) => s.text).join(" ");
      if (isInterruption(over, this.line)) this.hush();
      return;
    }
    this.publish({ quiet: false });
  }

  private draft(): string {
    const said = [...this.segments.entries()]
      .sort(([a], [b]) => a - b)
      .map(([, s]) => (s.overlap ? withoutEcho(s.text, this.line) : s.text));
    return fromSpeech([this.kept, ...said].join(" "));
  }

  private forget(): void {
    this.segments.clear();
    this.floor = this.newest;
    this.kept = "";
  }

  private lastVoiceAt(): number {
    // The recogniser reports words late, so the mic level is the better clock when we have it.
    const { meter } = this.deps;
    return meter.working && meter.lastVoiceAt ? meter.lastVoiceAt : this.lastWordsAt;
  }

  private tick(): void {
    const now = Date.now();
    const level = this.mic ? this.deps.meter.read() : 0;
    if (this.fillerDue && now >= this.fillerDue && this.waiting && this.sound && !this.speaking) {
      this.fillerDue = 0;
      this.line = FILLERS[this.fillers++ % FILLERS.length];
      this.play(() => undefined, () => undefined);
      return;
    }
    const draft = this.draft();
    let ending = 0;
    if (this.mic && this.open && !this.waiting && !this.speaking && this.segments.size > 0 && draft) {
      const need = pauseNeeded(draft, this.deps.pauseMs);
      const wordless = now - this.lastWordsAt;
      const silent = Math.min(wordless + LAG_MS, now - this.lastVoiceAt());
      ending = Math.min(1, Math.max(silent / need, wordless / (need + NOISE_EXTRA_MS)));
      if (ending >= 1 && wordless >= SETTLE_MS) return this.sendNow();
    }
    const quiet = this.mic && this.open && !this.waiting && !this.speaking && !draft && now - this.since > QUIET_MS;
    // Rounded, so the screen is only redrawn when something visible changes.
    this.publish({ level: Math.round(level * 10) / 10, ending: Math.round(ending * 20) / 20, quiet });
  }

  private publish(change: Partial<VoiceState> = {}): void {
    const phase: Phase = this.blocked
      ? "blocked"
      : this.speaking
        ? "speaking"
        : this.waiting
          ? "thinking"
          : this.mic
            ? "listening"
            : "muted";
    const next = { ...this.state, ...change, phase, draft: this.speaking || this.waiting ? "" : this.draft() };
    next.unsent = this.kept !== "" && this.segments.size === 0;
    if (phase !== "listening") next.ending = 0;
    const same = (Object.keys(next) as (keyof VoiceState)[]).every((k) => next[k] === this.state[k]);
    if (same) return;
    this.state = next;
    this.deps.onChange(next);
  }
}
