import { Badge } from "@/components/ui/badge";

/** Due-date pill: plain / today / overdue / none. EDITOR_UI §4.7 (`.dpill`). */
interface DuePillProps {
  /** ISO date `YYYY-MM-DD`, or null for "No date". */
  due: string | null;
  /** Today's date in the board's frame — caller decides. */
  todayISO: string;
  className?: string;
}

function DuePill({ due, todayISO, className }: DuePillProps) {
  if (due === null) {
    return (
      <Badge
        variant="secondary"
        size="chip"
        className={`min-w-14 text-center font-mono ${className ?? ""}`}
      >
        —
      </Badge>
    );
  }
  const [, month, day] = due.split("-");
  const monthName = new Date(Number(month) - 1, Number(day)).toLocaleString("en-US", {
    month: "short",
  });
  const label = `${monthName.toUpperCase()} ${String(Number(day))}`;
  if (due === todayISO) {
    return (
      <Badge
        variant="warning"
        size="chip"
        className={`min-w-14 text-center font-mono ${className ?? ""}`}
      >
        {label}
      </Badge>
    );
  }
  if (due < todayISO) {
    return (
      <Badge
        variant="down"
        size="chip"
        className={`min-w-14 text-center font-mono ${className ?? ""}`}
      >
        {label}
      </Badge>
    );
  }
  return (
    <Badge
      variant="secondary"
      size="chip"
      className={`min-w-14 text-center font-mono ${className ?? ""}`}
    >
      {label}
    </Badge>
  );
}

export { DuePill };
