"use client";

import { useCallback, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { ChatMessage, SessionView, TalkAction } from "@/lib/types";

/**
 * Rounds 2 and 3 are driven by the server: each answer goes to POST /sessions/{id}/talk and the
 * reply comes back as the new session view (transcript included). While waiting, the student's
 * line is shown straight away and the interviewer shows "…".
 */
export function useTalk(sessionId: string, setServer: (s: SessionView) => void) {
  const [thinking, setThinking] = useState(false);
  const [pendingLine, setPendingLine] = useState<ChatMessage | null>(null);
  const [error, setError] = useState("");
  const busy = useRef(false);

  const send = useCallback(
    async (action: TalkAction, text = ""): Promise<boolean> => {
      if (busy.current) return false;
      busy.current = true;
      setThinking(true);
      setError("");
      if (action === "answer") setPendingLine({ id: "pending", speaker: "user", text });
      try {
        setServer(await api.talk(sessionId, action, text));
        return true;
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
        return false;
      } finally {
        busy.current = false;
        setThinking(false);
        setPendingLine(null);
      }
    },
    [sessionId, setServer],
  );

  return { send, thinking, pendingLine, error };
}
