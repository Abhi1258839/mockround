export function Card({
  children,
  className = "",
  as: Tag = "section",
}: {
  children: React.ReactNode;
  className?: string;
  as?: "section" | "div" | "article";
}) {
  return <Tag className={`rounded-[var(--radius-card)] bg-card p-5 shadow-[0_1px_2px_rgba(21,23,28,0.06)] ${className}`}>{children}</Tag>;
}

export function Eyebrow({ children }: { children: React.ReactNode }) {
  return <p className="text-xs font-semibold uppercase tracking-wider text-muted">{children}</p>;
}
