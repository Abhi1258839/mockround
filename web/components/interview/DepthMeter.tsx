export function DepthMeter({ level, max = 4 }: { level: number; max?: number }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm">
      <span className="text-muted">Depth</span>
      <span className="flex gap-1" aria-hidden="true">
        {Array.from({ length: max }, (_, i) => (
          <span key={i} className={`h-2.5 w-2.5 rounded-full ${i < level ? "bg-accent" : "border border-muted/50"}`} />
        ))}
      </span>
      <span className="text-muted">
        (level {level} of {max})
      </span>
    </span>
  );
}
