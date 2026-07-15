import { cn } from "../../lib/utils";

interface ScoreGaugeProps {
  score: number;
}

const SIZE = 140;
const STROKE_WIDTH = 12;
const RADIUS = (SIZE - STROKE_WIDTH) / 2;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/** Score band -> Tailwind color classes, matching LocationCard's badge families. */
function bandClasses(score: number): { stroke: string; text: string } {
  if (score >= 80) {
    return { stroke: "stroke-green-400", text: "text-green-300" };
  }
  if (score >= 50) {
    return { stroke: "stroke-amber-400", text: "text-amber-300" };
  }
  return { stroke: "stroke-red-400", text: "text-red-300" };
}

/**
 * Circular gauge showing an audit's overall score (0-100), color-coded by
 * band. Built with plain SVG so it needs no charting dependency.
 */
export function ScoreGauge({ score }: ScoreGaugeProps) {
  const clamped = Math.max(0, Math.min(100, score));
  const { stroke, text } = bandClasses(clamped);
  const offset = CIRCUMFERENCE * (1 - clamped / 100);

  return (
    <div
      className="relative inline-flex items-center justify-center"
      style={{ width: SIZE, height: SIZE }}
      role="img"
      aria-label={`Overall score: ${Math.round(clamped)} out of 100`}
    >
      <svg width={SIZE} height={SIZE} className="-rotate-90">
        <circle
          cx={SIZE / 2}
          cy={SIZE / 2}
          r={RADIUS}
          strokeWidth={STROKE_WIDTH}
          fill="none"
          className="stroke-white/10"
        />
        <circle
          cx={SIZE / 2}
          cy={SIZE / 2}
          r={RADIUS}
          strokeWidth={STROKE_WIDTH}
          fill="none"
          strokeLinecap="round"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
          className={cn("transition-all duration-500", stroke)}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={cn("text-3xl font-bold", text)}>
          {Math.round(clamped)}
        </span>
        <span className="text-white/40 text-xs">/ 100</span>
      </div>
    </div>
  );
}
