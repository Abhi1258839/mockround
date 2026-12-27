// Level bars driven by the real mic (0 to 1).

export function MicLevel({ level, active = true }: { level: number; active?: boolean }) {
  return (
    <span className="inline-flex h-4 items-end gap-0.5" aria-hidden="true">
      {[0.6, 1, 0.8, 0.5].map((share, i) => (
        <span
          key={i}
          className={`w-1 rounded-sm transition-[height] duration-100 ${active ? "bg-success" : "bg-line"}`}
          style={{ height: `${20 + (active ? Math.min(1, level * 1.6) * share * 80 : 0)}%` }}
        />
      ))}
    </span>
  );
}
