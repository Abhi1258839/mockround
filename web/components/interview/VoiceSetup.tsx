"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { BrowserListener, canListen, type ListenProblem } from "@/lib/voice/listener";
import { MicMeter } from "@/lib/voice/meter";
import { PROBLEM_TEXT } from "@/lib/voice/problems";
import { loadVoiceSettings, PACE_LABEL, saveVoiceSettings, type Pace } from "@/lib/voice/settings";
import { BrowserSpeaker, canSpeak, watchVoices } from "@/lib/voice/speaker";
import { MicLevel } from "./MicLevel";

const SAMPLE = "Hi, I'm your interviewer today. Tell me about a project you enjoyed working on.";

/** Mic check, interviewer voice and pace. Shown in Setup once Voice is chosen (so only in the browser). */
export function VoiceSetup() {
  const [settings, setSettings] = useState(loadVoiceSettings);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [checking, setChecking] = useState(false);
  const [level, setLevel] = useState(0);
  const [heard, setHeard] = useState("");
  const [problem, setProblem] = useState<ListenProblem | null>(null);
  const [playing, setPlaying] = useState(false);
  const speaker = useRef<BrowserSpeaker | null>(null);

  useEffect(() => watchVoices(setVoices), []);
  useEffect(() => () => speaker.current?.cancel(), []);

  useEffect(() => {
    if (!checking) return;
    const listener = new BrowserListener();
    const meter = new MicMeter();
    listener.onSegments = (s) => setHeard(s.map((x) => x.text).join(" "));
    listener.onProblem = (p) => {
      setProblem(p);
      setChecking(false);
    };
    listener.start();
    meter.start().catch(() => undefined);
    const timer = setInterval(() => setLevel(Math.round(meter.read() * 10) / 10), 100);
    return () => {
      clearInterval(timer);
      listener.stop();
      meter.stop();
    };
  }, [checking]);

  function hearSample() {
    setChecking(false); // or the mic would pick up the sample
    speaker.current?.cancel();
    speaker.current = new BrowserSpeaker(settings.voice);
    setPlaying(true);
    const done = () => setPlaying(false);
    speaker.current.speak(SAMPLE, { onStart: () => undefined, onEnd: done, onBlocked: done });
  }

  if (!canListen()) return <p className="text-sm text-warning">{PROBLEM_TEXT.unsupported}</p>;

  return (
    <div className="space-y-3 rounded-xl border border-line p-3">
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          onClick={() => {
            setProblem(null);
            setHeard("");
            setChecking(!checking);
          }}
        >
          <Icon name={checking ? "check" : "mic"} /> {checking ? "Done" : "Check your mic"}
        </Button>
        {checking && <MicLevel level={level} />}
        <p className="min-w-0 flex-1 text-sm" aria-live="polite">
          {heard ? (
            <>
              <span className="font-medium text-success">Working.</span> Heard: {heard}
            </>
          ) : checking ? (
            <span className="text-muted">Say something, like &quot;big O of n log n&quot;.</span>
          ) : null}
        </p>
      </div>
      {problem && (
        <p role="alert" className="text-sm text-warning">
          {PROBLEM_TEXT[problem]}
        </p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="space-y-1 text-sm">
          <span className="font-medium">Interviewer&apos;s voice</span>
          <select
            value={settings.voice}
            onChange={(e) => setSettings(saveVoiceSettings({ voice: e.target.value }))}
            className="min-h-11 w-full rounded-xl border border-line bg-card px-3"
          >
            <option value="">{voices.length > 0 ? `Best available (${voices[0].name})` : "Best available"}</option>
            {voices.map((v) => (
              <option key={v.voiceURI} value={v.voiceURI}>
                {v.name}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="font-medium">Your answer ends after a pause of</span>
          <select
            value={settings.pace}
            onChange={(e) => setSettings(saveVoiceSettings({ pace: e.target.value as Pace }))}
            className="min-h-11 w-full rounded-xl border border-line bg-card px-3"
          >
            {(Object.keys(PACE_LABEL) as Pace[]).map((p) => (
              <option key={p} value={p}>
                {PACE_LABEL[p]}
              </option>
            ))}
          </select>
        </label>
      </div>
      {canSpeak() && (
        <Button variant="ghost" onClick={hearSample} disabled={playing}>
          <Icon name="sound" /> {playing ? "Playing…" : "Hear the interviewer"}
        </Button>
      )}
      <p className="text-xs text-muted">
        Your browser turns your speech into text, and may send the audio to Google (Chrome) or Microsoft (Edge) to do it. Voices
        marked Google or Online also send the interviewer&apos;s lines there. MockRound saves only the text. Headphones work best,
        and you can switch to typing at any time.
      </p>
    </div>
  );
}
