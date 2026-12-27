"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/** Milliseconds left on a round that started at `startedAt` and lasts `minutes`. */
export function useCountdown(startedAt: number | undefined, minutes: number, paused = false): number {
  const total = minutes * 60_000;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (paused) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [paused]);
  if (!startedAt) return total;
  return Math.max(0, total - (now - startedAt));
}

/**
 * Fakes a streamed interviewer reply.
 * `say` shows a short "thinking" pause, reveals the text a few characters at a time,
 * then calls `onDone` with the full text so the caller can save it to the transcript.
 * With `instant` (voice mode) there is no reveal: the line is read aloud straight away.
 */
export function useScriptedReply(instant = false) {
  const [streaming, setStreaming] = useState<string | null>(null);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const say = useCallback((text: string, onDone: (text: string) => void) => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
    if (instant) return onDone(text);
    setStreaming("");
    const step = 3;
    const start = 450;
    for (let i = step; i < text.length + step; i += step) {
      timers.current.push(setTimeout(() => setStreaming(text.slice(0, i)), start + (i / step) * 18));
    }
    timers.current.push(
      setTimeout(() => {
        setStreaming(null);
        onDone(text);
      }, start + (text.length / step) * 18 + 60),
    );
  }, [instant]);

  return { streaming, say, busy: streaming !== null };
}
