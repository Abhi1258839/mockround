"use client";

import dynamic from "next/dynamic";
import type { Language } from "@/lib/types";

// Monaco touches `window`, so it is loaded on the client only. We bundle the
// monaco-editor package instead of letting @monaco-editor/react fetch it from a CDN,
// so the editor works offline and on networks that block jsdelivr.
const Monaco = dynamic(
  async () => {
    // Run Monaco's language services in a web worker bundled with the app.
    self.MonacoEnvironment = {
      getWorker: () =>
        new Worker(new URL("monaco-editor/editor/editor.worker.js", import.meta.url), { type: "module" }),
    };
    const [{ default: Editor, loader }, monaco] = await Promise.all([
      import("@monaco-editor/react"),
      import("monaco-editor"),
    ]);
    loader.config({ monaco });
    return Editor;
  },
  {
    ssr: false,
    loading: () => <div className="flex h-full items-center justify-center text-sm text-muted">Loading editor…</div>,
  },
);

const MONACO_LANG: Record<Language, string> = {
  cpp: "cpp",
  java: "java",
  python: "python",
  javascript: "javascript",
};

export function CodeEditor({
  value,
  language,
  onChange,
  readOnly = false,
}: {
  value: string;
  language: Language;
  onChange: (v: string) => void;
  readOnly?: boolean;
}) {
  return (
    <div className="h-full min-h-[320px] overflow-hidden rounded-[var(--radius-card)] border border-line bg-card">
      <Monaco
        height="100%"
        language={MONACO_LANG[language]}
        value={value}
        onChange={(v) => onChange(v ?? "")}
        options={{
          readOnly,
          fontFamily: "var(--font-jetbrains-mono), monospace",
          fontSize: 14,
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          tabSize: 4,
          automaticLayout: true,
          padding: { top: 12 },
        }}
      />
    </div>
  );
}
