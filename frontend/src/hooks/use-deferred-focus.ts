// Deferred auto-focus for screens that open with an input (TODO N3.1 follow-up).
// A screen pushed onto the ScreenStack slides in over 400 ms; focusing its
// input on mount makes the soft keyboard rise mid-slide on touch devices,
// shoving the viewport around so the transition no longer reads like the
// input-less screens' (Settings). Deferring the focus past the transition
// keeps every pushed screen's entry an identical pure slide — the keyboard
// rises only after the screen has settled, the native-app pattern.
import * as React from "react";

/** screen-push-in is 400 ms; focus once it has fully settled. */
const FOCUS_DELAY_MS = 450;

function useDeferredFocus<T extends HTMLElement>(): React.RefObject<T | null> {
  const ref = React.useRef<T | null>(null);
  React.useEffect(() => {
    const timer = window.setTimeout(() => {
      ref.current?.focus();
    }, FOCUS_DELAY_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, []);
  return ref;
}

export { useDeferredFocus };
