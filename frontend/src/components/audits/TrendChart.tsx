import type { AuditReport } from "../../types/audit";

interface TrendChartProps {
  reports: AuditReport[];
}

const WIDTH = 480;
const HEIGHT = 160;
const PADDING = 24;

/**
 * Minimal inline SVG line chart plotting an audit history's overall_score
 * (0-100) over time. A single series, so it needs no legend — just a thin
 * line with a subtle baseline grid, matching the app's dark glass UI.
 * Deliberately simple: no charting library, no axis-label layout engine.
 */
export function TrendChart({ reports }: TrendChartProps) {
  const sorted = [...reports].sort(
    (a, b) =>
      new Date(a.generated_at).getTime() - new Date(b.generated_at).getTime()
  );

  if (sorted.length < 2) {
    return (
      <p className="text-white/60 text-sm">Not enough history yet.</p>
    );
  }

  const innerWidth = WIDTH - PADDING * 2;
  const innerHeight = HEIGHT - PADDING * 2;

  const points = sorted.map((report, index) => {
    const x =
      PADDING + (index / (sorted.length - 1)) * innerWidth;
    const clampedScore = Math.max(0, Math.min(100, report.overall_score));
    const y = PADDING + innerHeight * (1 - clampedScore / 100);
    return { x, y, report };
  });

  const polylinePoints = points.map((p) => `${p.x},${p.y}`).join(" ");
  const gridLines = [0, 50, 100];

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      width="100%"
      height={HEIGHT}
      role="img"
      aria-label="Overall score trend over time"
    >
      {gridLines.map((value) => {
        const y = PADDING + innerHeight * (1 - value / 100);
        return (
          <line
            key={value}
            x1={PADDING}
            y1={y}
            x2={WIDTH - PADDING}
            y2={y}
            className="stroke-white/10"
            strokeWidth={1}
          />
        );
      })}

      <polyline
        points={polylinePoints}
        fill="none"
        className="stroke-brand-400"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {points.map((p, index) => (
        <circle
          key={index}
          cx={p.x}
          cy={p.y}
          r={3}
          className="fill-brand-300"
        />
      ))}
    </svg>
  );
}
