import { Icon } from "@/components/ui/Icon";

export function TopicTabs({ subjects, current, done }: { subjects: string[]; current: number; done: boolean[] }) {
  return (
    <ol className="flex flex-wrap items-center gap-2 text-sm" aria-label="Subjects">
      <li className="text-muted">Topics:</li>
      {subjects.map((s, i) => (
        <li
          key={s}
          aria-current={i === current ? "step" : undefined}
          className={`flex items-center gap-1 rounded-full px-3 py-1 ${
            i === current ? "bg-accent text-white" : done[i] ? "bg-success-soft text-success" : "bg-bg text-muted"
          }`}
        >
          {s}
          {done[i] && i !== current && <Icon name="check" size={14} />}
        </li>
      ))}
    </ol>
  );
}
