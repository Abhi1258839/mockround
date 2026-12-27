"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { api } from "@/lib/api";
import { canListen } from "@/lib/voice/listener";
import { useVoice } from "@/lib/voice/useVoice";
import type { ChatMessage, Mode } from "@/lib/types";
import { useSession } from "./SessionProvider";
import { LiveAnswer, VoiceStatus } from "./VoiceBar";

export function InterviewerPanel({
  title = "Interviewer",
  messages,
  streaming,
  onSend,
  mode,
  disabled = false,
  placeholder = "Type your answer",
  actions,
  className = "",
  muteOn = 0,
}: {
  title?: string;
  messages: ChatMessage[];
  streaming: string | null;
  /** Resolves false if the answer didn't get through; it is then put back for another try. */
  onSend: (text: string) => Promise<boolean>;
  mode: Mode;
  disabled?: boolean;
  placeholder?: string;
  actions?: React.ReactNode;
  className?: string;
  /** The mic goes off whenever this changes (the student started typing code). */
  muteOn?: number;
}) {
  const { server } = useSession();
  const voiceMode = mode === "voice";
  const [text, setText] = useState("");
  const [typing, setTyping] = useState(() => !voiceMode || !canListen());
  const [micFor, setMicFor] = useState<number | null>(muteOn);
  const [soundOn, setSoundOn] = useState(true);
  const micOn = !typing && micFor === muteOn;
  const panelRef = useRef<HTMLElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const voice = useVoice({
    enabled: voiceMode,
    micOn,
    soundOn,
    messages,
    waiting: streaming !== null,
    open: !disabled,
    onSend,
    onTiming: (t) => void api.voiceTiming(server.id, t).catch(() => undefined),
    panel: panelRef,
  });
  const state = voice.state;
  const speaking = state?.phase === "speaking";

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
  }, [messages.length, streaming, state?.draft]);

  // Esc stops the interviewer talking.
  const { hush } = voice;
  useEffect(() => {
    if (!speaking) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && hush();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [speaking, hush]);

  async function send() {
    const t = text.trim();
    if (!t || disabled) return;
    hush();
    setText("");
    if (!(await onSend(t))) setText((now) => now || t);
  }

  function switchInput() {
    if (!typing) {
      const draft = voice.takeDraft();
      if (draft) setText(draft); // carry on typing what was being said
    } else setMicFor(muteOn);
    setTyping(!typing);
  }

  return (
    <section
      ref={panelRef}
      className={`flex min-h-0 flex-col rounded-[var(--radius-card)] border border-line bg-card ${className}`}
    >
      <p className="border-b border-line px-4 py-2 text-xs font-semibold tracking-wider text-muted uppercase">{title}</p>
      <div ref={listRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-3 text-sm" aria-live="polite">
        {messages.map((m) => (
          <Line key={m.id} speaker={m.speaker} text={m.text} />
        ))}
        {streaming !== null && <Line speaker="ai" text={streaming || "…"} />}
      </div>
      <div className="space-y-2 border-t border-line p-3">
        {typing ? (
          <div className="flex items-end gap-2">
            <label htmlFor={`${title}-input`} className="sr-only">
              Your answer
            </label>
            <textarea
              id={`${title}-input`}
              rows={2}
              value={text}
              disabled={disabled}
              placeholder={disabled ? "Wait for the interviewer…" : placeholder}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void send();
                }
              }}
              className="min-h-11 flex-1 resize-none rounded-xl border border-line px-3 py-2 text-sm focus:border-accent focus:outline-none disabled:bg-bg"
            />
            <Button onClick={send} disabled={disabled || !text.trim()} aria-label="Send">
              <Icon name="send" />
            </Button>
          </div>
        ) : (
          state && <LiveAnswer state={state} canSend={!disabled} onSend={voice.sendNow} />
        )}
        <div className="flex flex-wrap items-center gap-2">
          {voiceMode && state && (!typing || speaking) && <VoiceStatus state={state} />}
          {state?.phase === "blocked" && (
            <Button onClick={voice.replay}>
              <Icon name="play" /> Hear the question
            </Button>
          )}
          {speaking && (
            <Button variant="secondary" onClick={hush} title="Esc">
              Interrupt
            </Button>
          )}
          {voiceMode && !typing && (
            <Button
              variant={micOn && !state?.problem ? "ghost" : "primary"}
              onClick={() => {
                if (micOn && state?.problem) {
                  // The mic failed: off and on again.
                  setMicFor(null);
                  setTimeout(() => setMicFor(muteOn), 0);
                } else setMicFor(micOn ? null : muteOn);
              }}
            >
              <Icon name={micOn && !state?.problem ? "micOff" : "mic"} /> {micOn && !state?.problem ? "Mute" : "Talk"}
            </Button>
          )}
          {voiceMode && canListen() && (
            <Button variant="ghost" onClick={switchInput}>
              <Icon name={typing ? "mic" : "keyboard"} /> {typing ? "Use voice" : "Type instead"}
            </Button>
          )}
          {voiceMode && (
            <Button
              variant="ghost"
              onClick={() => setSoundOn(!soundOn)}
              aria-pressed={!soundOn}
              aria-label={soundOn ? "Turn the interviewer's voice off" : "Turn the interviewer's voice on"}
            >
              <Icon name={soundOn ? "sound" : "soundOff"} />
            </Button>
          )}
          {!typing && state?.lastTiming && state.phase !== "thinking" && (
            <span className="text-xs text-muted">Replied in {(state.lastTiming.totalMs / 1000).toFixed(1)} s</span>
          )}
          <div className="ml-auto flex flex-wrap gap-2">{actions}</div>
        </div>
        {voiceMode && !canListen() && (
          <p className="text-xs text-muted">This browser can&apos;t turn speech into text, so type your answers. For voice, use Chrome or Edge.</p>
        )}
      </div>
    </section>
  );
}

function Line({ speaker, text }: { speaker: "ai" | "user"; text: string }) {
  return (
    <p className="grid grid-cols-[2.5rem_1fr] gap-2">
      <span className={`font-semibold ${speaker === "ai" ? "text-accent" : "text-ink"}`}>{speaker === "ai" ? "AI:" : "You:"}</span>
      <span className="whitespace-pre-wrap">{text}</span>
    </p>
  );
}
