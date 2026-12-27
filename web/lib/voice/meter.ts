import { isAndroid } from "./listener";

/** How loud the mic is, and when it last heard a voice. Nothing is recorded. */
export interface Meter {
  start(): Promise<void>;
  stop(): void;
  /** 0 to 1, for the level bars. Call regularly: it also updates lastVoiceAt. */
  read(): number;
  /** False when the browser gives no levels; timing then relies on the recogniser. */
  readonly working: boolean;
  readonly lastVoiceAt: number;
}

export class MicMeter implements Meter {
  lastVoiceAt = 0;
  private ctx: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private analyser: AnalyserNode | null = null;
  private data = new Float32Array(1024);
  private floor = 0.01; // background noise, learned as we go
  private run = 0;

  get working(): boolean {
    return this.analyser !== null && this.ctx?.state === "running";
  }

  /** Rejects if the student refuses the mic or there is none. */
  async start(): Promise<void> {
    if (this.stream || isAndroid()) return; // Android lets only one part of the page use the mic
    const run = ++this.run;
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    if (run !== this.run) return stream.getTracks().forEach((t) => t.stop());
    this.stream = stream;
    this.ctx = new AudioContext();
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    this.ctx.createMediaStreamSource(stream).connect(this.analyser);
  }

  stop(): void {
    this.run++;
    this.stream?.getTracks().forEach((t) => t.stop());
    void this.ctx?.close();
    this.stream = this.ctx = this.analyser = null;
  }

  read(): number {
    if (!this.analyser) return 0;
    if (this.ctx?.state === "suspended") void this.ctx.resume();
    this.analyser.getFloatTimeDomainData(this.data);
    const rms = Math.sqrt(this.data.reduce((sum, x) => sum + x * x, 0) / this.data.length);
    this.floor += (rms - this.floor) * (rms < this.floor ? 0.3 : 0.005);
    if (rms > Math.max(0.01, this.floor * 2.5)) this.lastVoiceAt = Date.now();
    return Math.min(1, rms * 8);
  }
}
