// Animated level bars. Simulated in Phase 1; Phase 6 drives them from the real mic.

export function MicLevel({ active = true }: { active?: boolean }) {
  return (
    <span className="inline-flex h-4 items-end gap-0.5" aria-hidden="true">
      {[0, 1, 2, 3].map((i) => (
        <span
          key={i}
          className={`w-1 rounded-sm bg-success ${active ? "animate-pulse" : ""}`}
          style={{ height: `${30 + i * 22}%`, animationDelay: `${i * 120}ms` }}
        />
      ))}
    </span>
  );
}
