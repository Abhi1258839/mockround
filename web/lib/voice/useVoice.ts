"use client";

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import type { ChatMessage } from "@/lib/types";
import { VoiceConversation, type TurnTiming, type VoiceState } from "./conversation";
import { BrowserListener } from "./listener";
import { MicMeter } from "./meter";
import { loadVoiceSettings, PACE_MS } from "./settings";
import { BrowserSpeaker, canSpeak } from "./speaker";

// Lines already read out. Outside React, because each stage of a round has its own panel.
const heard = new Set<string>();

/** The interviewer's lines since the student last spoke that haven't been read out yet. */
function unheard(messages: ChatMessage[]): ChatMessage[] {
  const lastUser = messages.findLastIndex((m) => m.speaker === "user");
  return messages.slice(lastUser + 1).filter((m) => !heard.has(m.id));
}

interface Options {
  enabled: boolean;
  micOn: boolean;
  soundOn: boolean;
  messages: ChatMessage[];
  waiting: boolean;
  open: boolean;
  onSend: (text: string) => Promise<boolean | void> | void;
  onTiming: (t: TurnTiming) => void;
  /** Voice stays off while this element isn't on screen (the coding round on a phone). */
  panel: RefObject<HTMLElement | null>;
}

/** Connects a VoiceConversation to the chat on screen. `state` is null in text mode. */
export function useVoice({ enabled, micOn, soundOn, messages, waiting, open, onSend, onTiming, panel }: Options) {
  const [talk, setTalk] = useState<VoiceConversation | null>(null);
  const [state, setState] = useState<VoiceState | null>(null);
  const latest = useRef({ onSend, onTiming });
  useEffect(() => {
    latest.current = { onSend, onTiming };
  });

  useEffect(() => {
    if (!enabled || !panel.current?.getClientRects().length) return;
    const settings = loadVoiceSettings();
    const t = new VoiceConversation({
      listener: new BrowserListener(),
      speaker: new BrowserSpeaker(settings.voice),
      meter: new MicMeter(),
      pauseMs: PACE_MS[settings.pace],
      onSend: (text) => latest.current.onSend(text),
      onTiming: (timing) => latest.current.onTiming(timing),
      onChange: setState,
    });
    t.start();
    setTalk(t);
    return () => {
      t.stop();
      setTalk(null);
      setState(null);
    };
  }, [enabled, panel]);

  useEffect(() => talk?.setSound(soundOn && canSpeak()), [talk, soundOn]);
  useEffect(() => talk?.setTurn(waiting, open), [talk, waiting, open]);
  useEffect(() => talk?.setMic(micOn), [talk, micOn]);

  const lines = unheard(messages);
  const next = lines.map((m) => m.id).join(" ");
  const text = lines.map((m) => m.text).join(" ");
  useEffect(() => {
    if (!talk || !next) return;
    talk.say(text, () => next.split(" ").forEach((id) => heard.add(id)));
  }, [talk, next, text]);

  return {
    state,
    sendNow: useCallback(() => talk?.sendNow(), [talk]),
    hush: useCallback(() => talk?.hush(), [talk]),
    replay: useCallback(() => talk?.replay(), [talk]),
    takeDraft: useCallback(() => talk?.takeDraft() ?? "", [talk]),
  };
}
