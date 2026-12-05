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
  // NB: the 2-arg Date form is (year, month) — pass a dummy year + day so
  // (month, day) are not silently read as (year, monthIndex).
  const monthName = new Date(2000, Number(month) - 1, 1).toLocaleString("en-US", {
    month: "short",
  });
  // Day is zero-padded ("MAR 04") to match the board's `%b %d` chip format
  // (Q7.3 — shared vocabulary, see docs/EDITOR_UI.md).
  const label = `${monthName.toUpperCase()} ${String(Number(day)).padStart(2, "0")}`;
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
