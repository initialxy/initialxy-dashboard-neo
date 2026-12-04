import type * as React from "react";

import { Separator } from "@/components/ui/separator";

/** Grouped settings card with divided rows (EDITOR_UI §4.11, `.setcard`).
 *  Plain div, not the shadcn Card: the mock's `.setcard` has no border and
 *  the project `shadow-card`, while Card's base brings `border shadow-sm`. */
function SettingsCard({ children }: { children: React.ReactNode }) {
  return <div className="overflow-hidden rounded-lg bg-card shadow-card">{children}</div>;
}

interface SettingsRowProps {
  label: string;
  sub?: string;
  control: React.ReactNode;
}

function SettingsRow({ label, sub, control }: SettingsRowProps) {
  return (
    <>
      <div className="flex items-center justify-between gap-3 p-4">
        <div>
          <div className="text-title font-semibold">{label}</div>
          {sub ? (
            <div className="mt-0.5 text-caption font-medium text-muted-foreground">{sub}</div>
          ) : null}
        </div>
        {control}
      </div>
      <Separator className="last:hidden" />
    </>
  );
}

export { SettingsCard, SettingsRow };
