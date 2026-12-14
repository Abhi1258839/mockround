"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { createLocal, loadLocal, saveLocal, type LocalState } from "@/lib/interview/session";
import { Button } from "@/components/ui/Button";
import type { NextRequest, SessionView } from "@/lib/types";

interface SessionContextValue {
  /** The server's view of the interview: the source of truth for anything scored. */
  server: SessionView;
  setServer: (s: SessionView) => void;
  /** Browser-only conversation state. */
  local: LocalState;
  update: (fn: (s: LocalState) => LocalState) => void;
  /** POST /sessions/{id}/next and keep the new server view. */
  advance: (body?: NextRequest) => Promise<SessionView>;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}

export function SessionProvider({ sessionId, children }: { sessionId: string; children: React.ReactNode }) {
  const [server, setServer] = useState<SessionView | null>(null);
  const [local, setLocal] = useState<LocalState | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    api
      .session(sessionId)
      .then((s) => {
        if (!alive) return;
        setServer(s);
        // A new tab or a cleared browser starts a fresh conversation; scores are safe on the server.
        setLocal(loadLocal(sessionId) ?? createLocal(s.language, s.coding?.problems.length ?? 2));
      })
      .catch((e: unknown) => alive && setError(e instanceof ApiError ? e : new ApiError(0, String(e))));
    return () => {
      alive = false;
    };
  }, [sessionId, attempt]);

  const update = useCallback(
    (fn: (s: LocalState) => LocalState) => {
      setLocal((prev) => {
        if (!prev) return prev;
        const next = fn(prev);
        saveLocal(sessionId, next);
        return next;
      });
    },
    [sessionId],
  );

  const advance = useCallback(
    async (body: NextRequest = {}) => {
      const s = await api.next(sessionId, body);
      setServer(s);
      return s;
    },
    [sessionId],
  );

  if (error) {
    const notFound = error.status === 404;
    return (
      <div className="mx-auto max-w-md p-8 text-center">
        <h1 className="text-xl font-semibold">{notFound ? "Interview not found" : "Couldn't load the interview"}</h1>
        <p className="mt-2 text-muted">{notFound ? "This interview doesn't exist or belongs to another account." : error.message}</p>
        <div className="mt-6 flex justify-center gap-2">
          {!notFound && (
            <Button
              variant="secondary"
              onClick={() => {
                setError(null);
                setAttempt((a) => a + 1);
              }}
            >
              Try again
            </Button>
          )}
          <Link href="/interview/setup" className="inline-flex min-h-11 items-center rounded-xl bg-accent px-5 text-white">
            Set up an interview
          </Link>
        </div>
      </div>
    );
  }
  if (!server || !local) return <div className="p-8 text-muted">Loading interview…</div>;
  return <SessionContext.Provider value={{ server, setServer, local, update, advance }}>{children}</SessionContext.Provider>;
}

/** Sends the student to the screen for the interview's current round if they land on another one. */
export function useRoundGuard(round: "coding" | "fundamentals" | "resume"): boolean {
  const { server } = useSession();
  const router = useRouter();
  const onRound = server.status === "active" && server.currentRound === round;
  useEffect(() => {
    if (!onRound) {
      const target = server.status !== "active" || !server.currentRound ? "scorecard" : server.currentRound;
      router.replace(`/interview/${server.id}/${target}`);
    }
  }, [onRound, router, server.id, server.status, server.currentRound]);
  return onRound;
}
