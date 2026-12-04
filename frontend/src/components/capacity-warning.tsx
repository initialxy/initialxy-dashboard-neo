import { AlertTriangle } from "lucide-react";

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
    <Alert variant="warning" className="mx-0 mb-3 gap-2 rounded-lg px-3 py-2">
      <AlertTriangle aria-hidden />
      <AlertDescription className="text-body font-semibold">
        Board is at {count}/{max} — new {KIND_LABEL[kind]} won&apos;t be rendered on the board until
        you remove one.
      </AlertDescription>
    </Alert>
  );
}

export { CapacityWarning };
