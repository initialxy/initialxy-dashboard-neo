import { Badge } from "@/components/ui/badge";

/** `▲ 2.22%` / `▼ 0.51%` change chip. EDITOR_UI §4.7 (`.chip.up/.down`). */
interface ChangeChipProps {
  /** Percent change, e.g. 2.22 or -0.51. Sign decides up/down. */
  percent: number;
  className?: string;
}

function ChangeChip({ percent, className }: ChangeChipProps) {
  const up = percent >= 0;
  return (
    <Badge
      variant={up ? "up" : "down"}
      size="chip"
      className={className}
      aria-label={`${up ? "up" : "down"} ${Math.abs(percent).toFixed(2)} percent`}
    >
      {up ? "▲" : "▼"} {Math.abs(percent).toFixed(2)}%
    </Badge>
  );
}

export { ChangeChip };
