"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { supabaseBrowser } from "@/lib/supabase/client";
import { supabaseConfigured } from "@/lib/supabase/config";

function GoogleMark() {
  // Google's "G" mark, drawn with its four brand colours (required by Google's sign-in branding rules).
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.6 5.4 2.6 13.3l7.9 6.1C12.4 13.7 17.7 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.1 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.4c-.5 2.9-2.2 5.3-4.6 6.9l7.4 5.7c4.3-4 6.9-9.9 6.9-17.1z" />
      <path fill="#FBBC05" d="M10.5 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.1C.9 16.6 0 20.2 0 24s.9 7.4 2.6 10.7l7.9-6.1z" />
      <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.7c-2.1 1.4-4.8 2.3-8.5 2.3-6.3 0-11.6-4.2-13.5-10l-7.9 6.1C6.6 42.6 14.6 48 24 48z" />
    </svg>
  );
}

export function LoginCard() {
  const params = useSearchParams();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(params.get("error") ? "Sign-in didn't complete. Please try again." : "");

  async function signIn() {
    setBusy(true);
    setError("");
    const next = params.get("next") ?? "/home";
    const { error: err } = await supabaseBrowser().auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(next)}` },
    });
    if (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Card className="w-full max-w-sm space-y-5 text-center">
      <div>
        <h1 className="font-heading text-2xl font-bold">MockRound</h1>
        <p className="mt-2 text-sm text-muted">Practise placement interviews with an AI interviewer: coding, CS fundamentals and your resume.</p>
      </div>
      {supabaseConfigured ? (
        <Button variant="secondary" className="w-full" onClick={signIn} disabled={busy}>
          <GoogleMark /> {busy ? "Opening Google…" : "Continue with Google"}
        </Button>
      ) : (
        <p className="rounded-xl bg-warning-soft px-3 py-2 text-sm text-warning">
          Sign-in isn&apos;t set up yet: NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY are missing.
        </p>
      )}
      {error && <p className="text-sm text-error">{error}</p>}
    </Card>
  );
}
