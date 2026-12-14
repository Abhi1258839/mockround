"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { MicLevel } from "./MicLevel";
import type { ChatMessage, Mode } from "@/lib/types";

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
}: {
  title?: string;
  messages: ChatMessage[];
  streaming: string | null;
  onSend: (text: string) => void;
  mode: Mode;
  disabled?: boolean;
  placeholder?: string;
  actions?: React.ReactNode;
  className?: string;
}) {
  const [text, setText] = useState("");
  const [typing, setTyping] = useState(mode === "text");
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
  }, [messages.length, streaming]);

  function send() {
    const t = text.trim();
    if (!t || disabled) return;
    onSend(t);
    setText("");
  }

  return (
    <section className={`flex min-h-0 flex-col rounded-[var(--radius-card)] border border-line bg-card ${className}`}>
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
                  send();
                }
              }}
              className="min-h-11 flex-1 resize-none rounded-xl border border-line px-3 py-2 text-sm focus:border-accent focus:outline-none disabled:bg-bg"
            />
            <Button onClick={send} disabled={disabled || !text.trim()} aria-label="Send">
              <Icon name="send" />
            </Button>
          </div>
        ) : null}
        <div className="flex flex-wrap items-center gap-2">
          {mode === "voice" && (
            <span className="flex min-h-11 items-center gap-2 rounded-full bg-bg px-3 text-sm text-muted">
              <MicLevel active={!typing && streaming === null} />
              {streaming !== null ? "Speaking…" : "Listening… (voice arrives in Phase 6)"}
            </span>
          )}
          {mode === "voice" && (
            <Button variant="ghost" onClick={() => setTyping((t) => !t)}>
              <Icon name={typing ? "mic" : "keyboard"} /> {typing ? "Use voice" : "Type instead"}
            </Button>
          )}
          <div className="ml-auto flex flex-wrap gap-2">{actions}</div>
        </div>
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
