/** Tiny attribute-styled SVG line chart — same discipline as the board
 *  charts (presentation attributes only). EDITOR_UI §4.12 (`.spark`). */
interface SparklineProps {
  values: number[];
  /** CSS color for the stroke, e.g. `var(--color-success)`. */
  stroke: string;
  width?: number;
  height?: number;
  className?: string;
}

function Sparkline({ values, stroke, width = 96, height = 28, className }: SparklineProps) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = width / (values.length - 1);
  const points = values
    .map(
      (v, i) =>
        `${(i * step).toFixed(1)},${(height - 2 - ((v - min) / span) * (height - 4)).toFixed(1)}`,
    )
    .join(" ");
  return (
    <svg
      viewBox={[0, 0, width, height].join(" ")}
      preserveAspectRatio="none"
      className={`block h-7 w-full ${className ?? ""}`}
      role="img"
      aria-hidden
    >
      <polyline
        points={points}
        fill="none"
        stroke={stroke}
        strokeWidth={2}
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

export { Sparkline };
