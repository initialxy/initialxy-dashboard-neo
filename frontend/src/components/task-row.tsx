import type * as React from "react";

import { cn } from "@/lib/utils";
import { DuePill } from "@/components/due-pill";
import { RowShell } from "@/components/row-shell";

/**
 * Task row: title + due pill, overdue tint, muted beyond capacity.
 * EDITOR_UI §4.6 (`.trow`).
 */
interface TaskRowProps {
  title: string;
  due: string | null;
  todayISO: string;
  /** `muted` = beyond board capacity (content greys, chrome stays). */
  muted?: boolean | undefined;
  grip?: React.ComponentProps<"span"> | undefined;
  onDelete: () => void;
  onOpen: () => void;
}

function TaskRow({ title, due, todayISO, muted, grip, onDelete, onOpen }: TaskRowProps) {
  const overdue = due !== null && due < todayISO && !muted;
  return (
    <RowShell
      grip={grip}
      muted={muted}
      onDelete={onDelete}
      onOpen={onOpen}
      className="mb-3 rounded-lg px-4 py-3"
    >
      <div className="min-w-0 flex-1">
        {/* mock `.trow .txt`: wraps to (at most) two lines — never
            ellipsised mid-word; owner feedback against the mock */}
        <div
          className={cn(
            "line-clamp-2 text-title leading-snug font-medium",
            overdue && "text-destructive",
            muted && "text-muted-foreground",
          )}
        >
          {title}
        </div>
      </div>
      <DuePill
        due={due}
        todayISO={todayISO}
        className={cn(muted && "bg-muted text-muted-foreground")}
      />
    </RowShell>
  );
}

export { TaskRow };
