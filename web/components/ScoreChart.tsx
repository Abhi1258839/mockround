// A small dependency-free SVG line chart for overall score by interview.

export function ScoreChart({ values, min = 40, max = 90 }: { values: number[]; min?: number; max?: number }) {
  const w = 600;
  const h = 220;
  const pad = { l: 36, r: 16, t: 12, b: 28 };
  const x = (i: number) => pad.l + (i * (w - pad.l - pad.r)) / Math.max(1, values.length - 1);
  const y = (v: number) => pad.t + ((max - v) * (h - pad.t - pad.b)) / (max - min);
  const ticks = [50, 60, 70, 80];
  const d = values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-auto w-full" role="img" aria-label={`Overall score by interview: ${values.join(", ")}`}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={pad.l} x2={w - pad.r} y1={y(t)} y2={y(t)} stroke="#e4e4df" />
          <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" fontSize="12" fill="#5c6170">
            {t}
          </text>
        </g>
      ))}
      <path d={d} fill="none" stroke="#3451d1" strokeWidth={2.5} />
      {values.map((v, i) => (
        <g key={i}>
          <circle cx={x(i)} cy={y(v)} r={5} fill="#3451d1" />
          <text x={x(i)} y={h - 8} textAnchor="middle" fontSize="12" fill="#5c6170">
            {i + 1}
          </text>
        </g>
      ))}
    </svg>
  );
}
