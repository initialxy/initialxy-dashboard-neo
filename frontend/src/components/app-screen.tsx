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
      {/* Mock `.nav`: 4 px below the (real) status bar; on a PWA the status bar
          floats over the page, so reserve safe-area + breathing room. Slots are
          fixed-width wrappers so a lone leading/trailing button lands on the
          correct edge (justify-between alone parks a single child at the start). */}
      <nav
        className="relative flex items-center justify-between px-4 pb-3"
        style={{ paddingTop: "calc(env(safe-area-inset-top, 0px) + 16px)" }}
      >
        <div className="flex items-center">{leading}</div>
        <h1 className="absolute left-1/2 -translate-x-1/2 text-display font-extrabold tracking-tight">
          {title}
        </h1>
        <div className="flex items-center justify-end">{trailing}</div>
      </nav>
      {fixed}
      <main className={cn("flex-1 overflow-y-auto px-4 pb-24", scrollClassName)}>{children}</main>
      {/* mock `.botbar`: 12/16/24 padding — the 16 px edge matches the cards'
          inset so the buttons are exactly as wide as the cards above them */}
      {footer ? (
        <div className="absolute inset-x-0 bottom-0 flex gap-3 bg-linear-to-t from-background from-60% to-transparent px-4 pt-3 pb-6">
          {footer}
        </div>
      ) : null}
    </div>
  );
}

export { AppScreen };
