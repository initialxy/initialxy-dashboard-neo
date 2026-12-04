import type * as React from "react";

import { Card } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";

/** Grouped settings card with divided rows (EDITOR_UI §4.11, `.setcard`). */
function SettingsCard({ children }: { children: React.ReactNode }) {
  return <Card className="gap-0 overflow-hidden rounded-lg p-0 shadow-card">{children}</Card>;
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
