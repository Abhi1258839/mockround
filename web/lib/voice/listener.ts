// Speech to text. The rest of the app only knows the Listener interface, so a paid streaming
// service can replace the browser's recogniser without touching the conversation logic.

export interface Segment {
  /** Increases over time and is never reused, also when recognition restarts. */
  key: number;
  text: string;
}

export type ListenProblem = "denied" | "no-mic" | "offline" | "unsupported";

export interface Listener {
  start(): void;
  stop(): void;
  /** Forget what is being heard and listen afresh. */
  restart(): void;
  onSegments: (segments: Segment[]) => void;
  onProblem: (problem: ListenProblem) => void;
}

// The parts of the Web Speech API we use (TypeScript doesn't ship these types).
interface RecognitionEvent {
  results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }>;
}
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: RecognitionEvent) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  abort(): void;
}
type RecognitionClass = new () => Recognition;

function recognitionClass(): RecognitionClass | undefined {
  if (typeof window === "undefined") return undefined;
  const w = window as unknown as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

export function canListen(): boolean {
  return recognitionClass() !== undefined;
}

export const isAndroid = (): boolean => typeof navigator !== "undefined" && /android/i.test(navigator.userAgent);

const KEYS_PER_RUN = 10_000;
const MAX_FAILURES = 4;

/** Chrome and Edge's built-in recogniser. It stops by itself after a silence or about a minute, so it is restarted. */
export class BrowserListener implements Listener {
  onSegments: Listener["onSegments"] = () => undefined;
  onProblem: Listener["onProblem"] = () => undefined;
  private rec: Recognition | null = null;
  private wanted = false;
  private run = 0;
  private failures = 0;
  private retry: ReturnType<typeof setTimeout> | undefined;

  constructor(private lang = "en-IN") {}

  start(): void {
    if (this.wanted) return;
    this.wanted = true;
    this.failures = 0;
    this.open();
  }

  stop(): void {
    this.wanted = false;
    this.close();
  }

  restart(): void {
    if (!this.wanted) return;
    this.close();
    this.open();
  }

  private close(): void {
    clearTimeout(this.retry);
    const rec = this.rec;
    this.rec = null;
    if (!rec) return;
    rec.onresult = rec.onerror = rec.onend = null;
    rec.abort();
  }

  private open(): void {
    const Rec = recognitionClass();
    if (!Rec) return this.fail("unsupported");
    const rec = new Rec();
    this.rec = rec;
    const base = ++this.run * KEYS_PER_RUN;
    rec.lang = this.lang;
    rec.continuous = !isAndroid(); // Android repeats earlier results in continuous mode
    rec.interimResults = true;
    rec.onresult = (e) => {
      this.failures = 0;
      this.onSegments(Array.from(e.results, (r, i) => ({ key: base + i, text: r[0].transcript.trim() })));
    };
    rec.onerror = ({ error }) => {
      if (error === "not-allowed" || error === "service-not-allowed") this.fail("denied");
      else if (error === "audio-capture") this.fail("no-mic");
      else if (error === "language-not-supported" && this.lang !== "en-US") this.lang = "en-US";
      else if (error !== "no-speech" && error !== "aborted" && ++this.failures >= MAX_FAILURES) this.fail("offline");
    };
    rec.onend = () => {
      if (this.rec !== rec) return;
      this.rec = null;
      if (this.wanted) this.retry = setTimeout(() => this.open(), 100 + this.failures * 500);
    };
    try {
      rec.start();
    } catch {
      // The previous run hasn't let go of the mic yet.
      this.rec = null;
      if (++this.failures >= MAX_FAILURES) this.fail("offline");
      else this.retry = setTimeout(() => this.open(), 300);
    }
  }

  private fail(problem: ListenProblem): void {
    this.stop();
    this.onProblem(problem);
  }
}
