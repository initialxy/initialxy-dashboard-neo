import * as React from "react";
import { Routes, useLocation, type Location } from "react-router-dom";

import { EXIT_MS } from "@/lib/motion";
import { cn } from "@/lib/utils";

/**
 * iOS-style navigation stack over react-router (TODO N3.1): screens stack as
 * absolutely-positioned layers. Forward navigation slides the new screen in
 * from the right while the screen beneath eases a quarter-width left (the
 * iOS push parallax); going back — via the browser back gesture (POP) or by
 * navigating to a pathname already in the stack (save → home, BackButton) —
 * slides the top screen out to the right while the one beneath slides back
 * from its offset to rest.
 *
 * The stack is pruned to the previous screen on push, so memory stays bounded
 * and the "beneath" screen is always exactly one deep, like iOS.
 */

interface ScreenEntry {
  key: string;
  location: Location;
  /** set on push — drives the slide-in animation (runs once, on mount). */
  entering: boolean;
  /** set when popped-over — drives the slide-out animation. */
  exiting: boolean;
}

/** Pure classification of a router-location change against the current stack
 *  (Q5.4 — extracted verbatim so the three cases are unit-testable):
 *  - already the top layer (same key) → unchanged;
 *  - POP/RETURN to a rendered layer (by key, or by pathname for a PUSH onto
 *    an existing screen like save → home) → layers above it exit;
 *  - genuine push → prune to the previous screen beneath, add as entering. */
function nextEntries(prev: ScreenEntry[], location: Location): ScreenEntry[] {
  const byKey = prev.findIndex((e) => e.location.key === location.key);
  if (byKey === prev.length - 1) return prev; // already the top layer
  if (byKey >= 0) {
    return prev.map((e, i) => (i > byKey ? { ...e, exiting: true } : e));
  }
  let byPath = -1;
  for (let i = prev.length - 1; i >= 0; i -= 1) {
    if (prev[i]?.location.pathname === location.pathname) {
      byPath = i;
      break;
    }
  }
  if (byPath >= 0 && byPath !== prev.length - 1) {
    return prev.map((e, i) => (i > byPath ? { ...e, exiting: true } : e));
  }
  return prev.slice(-1).concat({ key: location.key, location, entering: true, exiting: false });
}

function ScreenStack({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const [entries, setEntries] = React.useState<ScreenEntry[]>(() => [
    { key: location.key, location, entering: false, exiting: false },
  ]);

  React.useEffect(() => {
    setEntries((prev) => nextEntries(prev, location));
  }, [location]);

  // unmount popped layers once their slide-out has finished
  React.useEffect(() => {
    if (!entries.some((e) => e.exiting)) return;
    const timer = window.setTimeout(() => {
      setEntries((prev) => prev.filter((e) => !e.exiting));
    }, EXIT_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [entries]);

  const top = entries.length - 1;
  const popping = entries[top]?.exiting ?? false;

  return (
    <div className="relative h-dvh overflow-hidden">
      {entries.map((entry, i) => (
        <div
          key={entry.key}
          className={cn(
            "absolute inset-0 bg-background",
            entry.exiting && "pointer-events-none animate-screen-out motion-reduce:animate-none",
            !entry.exiting &&
              i === top &&
              entry.entering &&
              "animate-screen-in motion-reduce:animate-none",
            // the layer under the top one carries the push parallax: it eases
            // left while a screen is being pushed over it, and slides back to
            // rest while the top screen pops away. `both` fill keeps the -25%
            // offset pinned while covered, so the pop's `screen-back` starts
            // exactly where the push left it.
            !entry.exiting &&
              i === top - 1 &&
              (popping
                ? "animate-screen-back motion-reduce:animate-none"
                : "animate-screen-under motion-reduce:animate-none"),
          )}
          style={{ zIndex: i + 1 }}
        >
          <Routes location={entry.location}>{children}</Routes>
        </div>
      ))}
    </div>
  );
}

export { ScreenStack, nextEntries };
export type { ScreenEntry };
