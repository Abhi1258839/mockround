import type { Mode } from "@/lib/types";

// Voice choices are about this computer (its voices, its mic), so they stay in this browser.

export type Pace = "quick" | "normal" | "patient";

/** Silence that ends an answer. Longer feels slower; shorter can cut off someone who is thinking. */
export const PACE_MS: Record<Pace, number> = { quick: 1300, normal: 2000, patient: 3500 };
export const PACE_LABEL: Record<Pace, string> = {
  quick: "Quick: 1.3 seconds",
  normal: "Normal: 2 seconds",
  patient: "Patient: 3.5 seconds",
};

export interface VoiceSettings {
  pace: Pace;
  voice: string; // voiceURI; "" = pick the best one
  mode: Mode | null; // what was used last time
}

const KEY = "mockround.voice";
const DEFAULTS: VoiceSettings = { pace: "normal", voice: "", mode: null };

export function loadVoiceSettings(): VoiceSettings {
  try {
    const raw = JSON.parse(window.localStorage.getItem(KEY) ?? "{}") as Partial<VoiceSettings>;
    const s = { ...DEFAULTS, ...raw };
    return s.pace in PACE_MS ? s : { ...s, pace: "normal" };
  } catch {
    return DEFAULTS;
  }
}

export function saveVoiceSettings(change: Partial<VoiceSettings>): VoiceSettings {
  const next = { ...loadVoiceSettings(), ...change };
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // private window: the choice lasts until the page closes
  }
  return next;
}
