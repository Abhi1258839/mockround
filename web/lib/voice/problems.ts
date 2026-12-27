import type { ListenProblem } from "./listener";

export const PROBLEM_TEXT: Record<ListenProblem, string> = {
  denied: "The mic is blocked. Allow it from the icon next to the address bar, then turn the mic on again. You can also type.",
  "no-mic": "No microphone found. Plug one in and turn the mic on again, or type instead.",
  offline: "Speech recognition can't be reached. Check your internet and turn the mic on again, or type instead.",
  unsupported: "This browser can't turn speech into text. Use Chrome or Edge for voice, or type instead.",
};
