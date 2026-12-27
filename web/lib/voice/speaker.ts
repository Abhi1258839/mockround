import { sentences } from "./text";

// Text to speech, behind an interface for the same reason as Listener.

export interface SpeakEvents {
  onStart: () => void;
  onEnd: () => void;
  /** The browser won't play sound until the student has clicked something on the page. */
  onBlocked: () => void;
}

export interface Speaker {
  speak(text: string, events: SpeakEvents): void;
  cancel(): void;
}

export function canSpeak(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined";
}

/** English voices, best first: natural online voices, then Google's, then the computer's own; Indian English preferred. */
export function rankVoices<V extends { name: string; lang: string; default?: boolean }>(voices: V[]): V[] {
  const score = (v: V) =>
    (/natural|neural|premium|enhanced/i.test(v.name) ? 8 : /google/i.test(v.name) ? 4 : 0) +
    (/^en[-_]IN/i.test(v.lang) ? 3 : /^en[-_](GB|US)/i.test(v.lang) ? 1 : 0) +
    (v.default ? 0.5 : 0);
  return voices.filter((v) => /^en\b|^en_/i.test(v.lang)).sort((a, b) => score(b) - score(a));
}

/** Voices load in the background in Chrome: calls back now and again when the list changes. */
export function watchVoices(fn: (voices: SpeechSynthesisVoice[]) => void): () => void {
  if (!canSpeak()) return () => undefined;
  const update = () => fn(rankVoices(window.speechSynthesis.getVoices()));
  update();
  window.speechSynthesis.addEventListener("voiceschanged", update);
  return () => window.speechSynthesis.removeEventListener("voiceschanged", update);
}

const START_TIMEOUT_MS = 4000;

export class BrowserSpeaker implements Speaker {
  private turn = 0; // callbacks from a cancelled line are ignored
  private current: SpeechSynthesisUtterance | null = null; // Chrome loses events of collected utterances
  private timer: ReturnType<typeof setTimeout> | undefined;

  constructor(private voiceURI = "") {}

  speak(text: string, { onStart, onEnd, onBlocked }: SpeakEvents): void {
    this.cancel();
    const turn = this.turn;
    const parts = sentences(text);
    const synth = window.speechSynthesis;
    const voices = rankVoices(synth.getVoices());
    const voice = voices.find((v) => v.voiceURI === this.voiceURI) ?? voices[0];
    let started = false;

    const play = (i: number) => {
      if (turn !== this.turn) return;
      if (i >= parts.length) {
        this.current = null;
        return onEnd();
      }
      const u = new SpeechSynthesisUtterance(parts[i]);
      this.current = u;
      u.lang = voice?.lang ?? "en-US";
      if (voice) u.voice = voice;
      let over = false;
      const next = () => {
        if (over || turn !== this.turn) return;
        over = true;
        clearTimeout(this.timer);
        play(i + 1);
      };
      // Some voices never report the end, or never start: carry on rather than hang the interview.
      const giveUp = () => {
        if (over || turn !== this.turn) return;
        synth.cancel();
        next();
      };
      u.onstart = () => {
        if (over || turn !== this.turn) return;
        clearTimeout(this.timer);
        this.timer = setTimeout(giveUp, 5000 + parts[i].length * 130);
        if (!started) onStart();
        started = true;
      };
      u.onend = next;
      u.onerror = (e) => {
        if (over || turn !== this.turn) return;
        if (e.error === "not-allowed") {
          this.cancel();
          onBlocked();
        } else next();
      };
      this.timer = setTimeout(giveUp, START_TIMEOUT_MS);
      synth.speak(u);
    };
    // Chrome can drop a line spoken in the same moment as cancel().
    this.timer = setTimeout(() => play(0), 50);
  }

  cancel(): void {
    this.turn++;
    clearTimeout(this.timer);
    this.current = null;
    if (canSpeak()) window.speechSynthesis.cancel();
  }
}
