import type * as React from "react";

import { GripVertical } from "lucide-react";

import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

/** Drag handle for sortable rows. EDITOR_UI §3 (`.grip`). */
function Grip({ className, ...props }: React.ComponentProps<"span">) {
  return (
    <span
      className={cn(
        "flex w-5 cursor-grab touch-none items-center justify-center text-muted-foreground select-none",
        className,
      )}
      {...props}
    >
      <GripVertical className="size-4" aria-hidden />
    </span>
  );
}

/** Row shell shared by stock cards and task rows: grip + content + delete.
 *  EDITOR_UI §4.4 — flex-based so no arbitrary grid template is needed. */
interface RowShellProps {
  grip?: React.ComponentProps<typeof Grip> | undefined;
  muted?: boolean | undefined;
  onDelete: () => void;
  /** Tap target for open-in-editor; the row body is a button. */
  onOpen?: (() => void) | undefined;
  className?: string | undefined;
  children: React.ReactNode;
}

function RowShell({ grip, muted, onDelete, onOpen, className, children }: RowShellProps) {
  const body = (
    <>
      <div className="flex flex-1 items-center gap-2 overflow-hidden">{children}</div>
      <Button
        variant="destructive-soft"
        size="icon-sm"
        aria-label="Delete"
        className="rounded-full"
        onClick={(event) => {
          event.stopPropagation();
          onDelete();
        }}
      >
        ×
      </Button>
    </>
  );

  const shell = (
    <div
      className={cn(
        "flex h-21 items-center gap-2 rounded-2xl bg-card p-4 shadow-card",
        muted && "opacity-60",
        className,
      )}
    >
      {grip ? <Grip {...grip} /> : null}
      {body}
    </div>
  );

  if (onOpen) {
    return (
      <button type="button" className="block w-full text-left" onClick={onOpen}>
        {shell}
      </button>
    );
  }
  return shell;
}

export { RowShell };
