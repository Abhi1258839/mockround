"use client";

import Link from "next/link";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { loadSession, saveSession, type SessionState } from "@/lib/interview/session";

interface SessionContextValue {
  session: SessionState;
  update: (fn: (s: SessionState) => SessionState) => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}

export function SessionProvider({ sessionId, children }: { sessionId: string; children: React.ReactNode }) {
  const [session, setSession] = useState<SessionState | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    // sessionStorage is only available in the browser, so load after mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSession(loadSession(sessionId));
    setLoaded(true);
  }, [sessionId]);

  const update = useCallback((fn: (s: SessionState) => SessionState) => {
    setSession((prev) => {
      if (!prev) return prev;
      const next = fn(prev);
      saveSession(next);
      return next;
    });
  }, []);

  if (!loaded) return <div className="p-8 text-muted">Loading interview…</div>;
  if (!session) {
    return (
      <div className="mx-auto max-w-md p-8 text-center">
        <h1 className="text-xl font-semibold">Interview not found</h1>
        <p className="mt-2 text-muted">This interview isn&apos;t in this browser tab. Start a new one.</p>
        <Link href="/interview/setup" className="mt-6 inline-flex min-h-11 items-center rounded-xl bg-accent px-5 text-white">
          Set up an interview
        </Link>
      </div>
    );
  }
  return <SessionContext.Provider value={{ session, update }}>{children}</SessionContext.Provider>;
}
