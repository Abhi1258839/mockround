import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { VoiceConversation, type VoiceDeps, type VoiceState } from "./conversation";
import type { Listener } from "./listener";
import type { SpeakEvents } from "./speaker";

const QUESTION = "What is an index in a database?";

function setup(onSend: VoiceDeps["onSend"] = () => undefined, meterWorking = false) {
  const listener: Listener & { restarts: number } = {
    restarts: 0,
    start: () => undefined,
    stop: () => undefined,
    restart() {
      this.restarts++;
    },
    onSegments: () => undefined,
    onProblem: () => undefined,
  };
  const spoken: string[] = [];
  let events: SpeakEvents | null = null;
  const speaker = {
    speak: (text: string, e: SpeakEvents) => {
      spoken.push(text);
      events = e;
    },
    cancel: vi.fn(() => {
      events = null;
    }),
  };
  const meter = { start: async () => undefined, stop: () => undefined, read: () => 0, working: meterWorking, lastVoiceAt: 0 };
  const send = vi.fn(onSend);
  const timings: number[] = [];
  let state: VoiceState | null = null;
  const talk = new VoiceConversation({
    listener,
    speaker,
    meter,
    pauseMs: 2000,
    onSend: send,
    onChange: (s) => (state = s),
    onTiming: (t) => timings.push(t.totalMs),
  });
  talk.start();
  talk.setMic(true);
  talk.setTurn(false, true);
  let key = 0;
  return {
    talk,
    listener,
    speaker,
    meter,
    send,
    spoken,
    timings,
    state: () => state!,
    /** The recogniser hears a new phrase, or a longer version of the current one. */
    hear: (text: string, same = false) => listener.onSegments([{ key: same ? key : ++key, text }]),
    voiceStarts: () => events!.onStart(),
    voiceEnds: () => events!.onEnd(),
    blocked: () => events!.onBlocked(),
  };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("the student's turn", () => {
  it("sends the whole answer once, after a pause", () => {
    const t = setup();
    t.hear("An index is a structure");
    vi.advanceTimersByTime(1500);
    t.hear("that makes lookups big o of log n");
    vi.advanceTimersByTime(1500);
    expect(t.send).not.toHaveBeenCalled();
    expect(t.state().draft).toBe("An index is a structure that makes lookups O(log n)");
    vi.advanceTimersByTime(3000);
    expect(t.send).toHaveBeenCalledExactlyOnceWith("An index is a structure that makes lookups O(log n)");
    expect(t.state()).toMatchObject({ phase: "thinking", draft: "" });
  });

  it("waits while the sentence is unfinished", () => {
    const t = setup();
    t.hear("It is faster because");
    vi.advanceTimersByTime(3500);
    expect(t.send).not.toHaveBeenCalled();
  });

  it("isn't held up for ever by a noisy room, nor cut off when the mic is too quiet to measure", () => {
    const noisy = setup(undefined, true);
    noisy.hear("A stack is last in first out");
    for (let i = 0; i < 40; i++) {
      noisy.meter.lastVoiceAt = Date.now();
      vi.advanceTimersByTime(100);
    }
    expect(noisy.send).toHaveBeenCalledOnce();

    const faint = setup(undefined, true);
    faint.meter.lastVoiceAt = Date.now() - 60_000;
    faint.hear("A stack is last in");
    vi.advanceTimersByTime(1000);
    expect(faint.send).not.toHaveBeenCalled();
  });

  it("keeps an answer that didn't reach the server, for the student to send again", async () => {
    const t = setup(async () => false);
    t.hear("My answer");
    await vi.advanceTimersByTimeAsync(5000);
    expect(t.send).toHaveBeenCalledOnce(); // no automatic retries
    expect(t.state()).toMatchObject({ phase: "listening", draft: "My answer", unsent: true });
    t.talk.sendNow();
    expect(t.send).toHaveBeenCalledTimes(2);
  });

  it("doesn't send while the mic is off", () => {
    const t = setup();
    t.hear("I will use a hash map");
    t.talk.setMic(false);
    vi.advanceTimersByTime(10_000);
    expect(t.send).not.toHaveBeenCalled();
    expect(t.state()).toMatchObject({ phase: "muted", draft: "I will use a hash map" });
  });

  it("says when it has heard nothing for a while", () => {
    const t = setup();
    vi.advanceTimersByTime(21_000);
    expect(t.state().quiet).toBe(true);
  });
});

describe("the interviewer's turn", () => {
  it("reads the line, then listens", () => {
    const t = setup();
    const heard = vi.fn();
    t.talk.say("Is `O(n)` possible?", heard);
    expect(t.spoken).toEqual(["Is O of n possible?"]);
    expect(t.state().phase).toBe("speaking");
    t.voiceEnds();
    expect(t.state().phase).toBe("listening");
    expect(heard).toHaveBeenCalledOnce();
  });

  it("isn't interrupted by its own voice, and that voice isn't taken for an answer", () => {
    const t = setup();
    t.talk.say(QUESTION);
    t.hear("what is an index in");
    expect(t.state().phase).toBe("speaking");
    t.voiceEnds();
    t.hear("what is an index in a database", true);
    vi.advanceTimersByTime(10_000);
    expect(t.send).not.toHaveBeenCalled();
  });

  it("stops when the student talks over it, and keeps what they said", () => {
    const t = setup();
    t.talk.say(QUESTION);
    t.hear("what is an sorry can you repeat");
    expect(t.speaker.cancel).toHaveBeenCalled();
    expect(t.state()).toMatchObject({ phase: "listening", draft: "sorry can you repeat" });
  });

  it("ignores words said while it was thinking", () => {
    const t = setup();
    t.hear("First answer");
    t.talk.sendNow();
    t.hear("mumbling to myself");
    t.talk.setTurn(false, true);
    vi.advanceTimersByTime(10_000);
    expect(t.send).toHaveBeenCalledOnce();
  });

  it("fills a long wait, and measures last word to first word of the real reply", () => {
    const t = setup();
    t.hear("First answer");
    vi.advanceTimersByTime(2100); // sent after 2 s of silence
    expect(t.send).toHaveBeenCalledOnce();
    t.talk.setTurn(true, false);
    vi.advanceTimersByTime(4000);
    expect(t.spoken).toEqual(["One moment."]);
    t.voiceStarts();
    t.voiceEnds();
    expect(t.timings).toEqual([]);
    t.talk.setTurn(false, true);
    t.talk.say("Good. And a hash index?");
    vi.advanceTimersByTime(200);
    t.voiceStarts();
    expect(t.timings).toEqual([6300]);
  });

  it("asks for a click when the browser blocks sound, then plays the same line", () => {
    const t = setup();
    t.talk.say(QUESTION);
    t.blocked();
    expect(t.state().phase).toBe("blocked");
    t.talk.replay();
    expect(t.spoken).toEqual([QUESTION, QUESTION]);
    expect(t.state().phase).toBe("speaking");
  });

  it("stays silent with the sound off", () => {
    const t = setup();
    t.talk.setSound(false);
    t.talk.say(QUESTION);
    expect(t.spoken).toEqual([]);
    expect(t.state().phase).toBe("listening");
  });
});
