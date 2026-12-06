import { Alert, AlertDescription } from "@/components/ui/alert";

/** Recurring capacity warning copy (EDITOR_UI §4.8, `.capwarn`). */
interface CapacityWarningProps {
  kind: "stocks" | "tasks";
  count: number;
  max: number;
}

const KIND_LABEL: Record<CapacityWarningProps["kind"], string> = {
  stocks: "stocks",
  tasks: "tasks",
};

function CapacityWarning({ kind, count, max }: CapacityWarningProps) {
  return (
    // mock `.capwarn`: icon vertically centered against the wrapped text
    <Alert
      variant="warning"
      className="mx-0 mb-3 items-center gap-2 rounded-lg px-3 py-2 [&>svg]:translate-y-0"
    >
      {/* mock `.capwarn` icon: filled amber disc with an exclamation mark
          (inline svg so the Alert grid's has-[>svg] icon column applies) */}
      <svg viewBox="0 0 20 20" aria-hidden>
        <circle cx="10" cy="10" r="10" fill="var(--color-warning)" />
        <rect x="9" y="4.5" width="2" height="6.5" rx="1" fill="var(--color-warning-foreground)" />
        <circle cx="10" cy="14" r="1.3" fill="var(--color-warning-foreground)" />
      </svg>
      <AlertDescription className="text-body font-semibold">
        Board is at {count}/{max} — new {KIND_LABEL[kind]} won&apos;t be rendered on the board until
        you remove one.
      </AlertDescription>
    </Alert>
  );
}

export { CapacityWarning };
