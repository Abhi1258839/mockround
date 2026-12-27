import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { PROBLEM_TEXT } from "@/lib/voice/problems";
import type { VoiceState } from "@/lib/voice/conversation";
import { MicLevel } from "./MicLevel";

const LABEL: Record<VoiceState["phase"], string> = {
  speaking: "Speaking…",
  thinking: "Thinking…",
  listening: "Listening…",
  muted: "Mic off",
  blocked: "Waiting for you",
};

/** What the student is saying right now, before it's sent. */
export function LiveAnswer({ state, canSend, onSend }: { state: VoiceState; canSend: boolean; onSend: () => void }) {
  if (state.problem) return <p className="text-sm text-warning">{PROBLEM_TEXT[state.problem]}</p>;
  if (!state.draft) {
    return state.quiet ? (
      <p className="text-sm text-muted">Take your time. If you&apos;re already talking and nothing shows here, check your mic or type instead.</p>
    ) : null;
  }
  return (
    <div className="flex items-end gap-2">
      <div className="min-w-0 flex-1 rounded-xl bg-accent-soft px-3 py-2 text-sm">
        <p className="max-h-24 overflow-y-auto">{state.draft}</p>
        <div className="mt-2 h-1 overflow-hidden rounded-full bg-card" aria-hidden="true">
          <div className="h-full bg-accent" style={{ width: `${state.ending > 0.25 ? state.ending * 100 : 0}%` }} />
        </div>
        <p className="mt-1 text-xs text-muted">
          {state.unsent
            ? "This didn't get through. Press send to try again."
            : state.phase === "listening"
              ? "Sends when you pause. Keep talking to add more."
              : "Not sent yet."}
        </p>
      </div>
      <Button onClick={onSend} disabled={!canSend} aria-label="Send now">
        <Icon name="send" />
      </Button>
    </div>
  );
}

export function VoiceStatus({ state }: { state: VoiceState }) {
  return (
    <span className="flex min-h-11 items-center gap-2 rounded-full bg-bg px-3 text-sm text-muted" role="status">
      <MicLevel level={state.level} active={state.phase === "listening"} />
      {LABEL[state.phase]}
    </span>
  );
}
