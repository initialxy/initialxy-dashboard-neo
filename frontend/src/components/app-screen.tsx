import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * The recurring screen chrome: nav (leading slot, centered title, trailing
 * slot), scroll area, sticky bottom bar with the mock's fade gradient.
 * EDITOR_UI §4.1 — used by all four screens.
 */
interface AppScreenProps {
  title: string;
  leading?: React.ReactNode;
  trailing?: React.ReactNode;
  /** Fixed (non-scrolling) area rendered above the scroll area, e.g. the
   * search bar + capacity warning on the add-stock screen. */
  fixed?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
  scrollClassName?: string;
}

function AppScreen({
  title,
  leading,
  trailing,
  fixed,
  children,
  footer,
  scrollClassName,
}: AppScreenProps) {
  return (
    <div className="relative flex h-dvh flex-col bg-background text-foreground">
      <nav className="relative flex items-center justify-between px-4 pt-1 pb-3">
        {leading}
        <h1 className="absolute left-1/2 -translate-x-1/2 text-display font-extrabold tracking-tight">
          {title}
        </h1>
        {trailing}
      </nav>
      {fixed}
      <main className={cn("flex-1 overflow-y-auto px-4 pb-24", scrollClassName)}>{children}</main>
      {footer ? (
        <div className="absolute inset-x-0 bottom-0 flex gap-3 bg-linear-to-t from-background from-60% to-transparent p-3 pb-6">
          {footer}
        </div>
      ) : null}
    </div>
  );
}

export { AppScreen };
