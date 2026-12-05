// Motion vocabulary (Q4.6): every JS-side duration constant lives here, so
// the timing language has one owner. Each constant names the CSS token it
// must stay in sync with (`frontend/src/styles/globals.css`). Values are
// unchanged from the call sites they were collected from.

/** Screen-stack exit: must cover `--animate-screen-out` (400 ms) before the
 *  layer unmounts. */
export const EXIT_MS = 420;

/** Deferred auto-focus: `screen-push-in` is 400 ms — focus once the pushed
 *  screen has fully settled, so the soft keyboard doesn't rise mid-slide. */
export const FOCUS_DELAY_MS = 450;

/** Row removal: the shrink-out (`--animate-shrink-out`, 200 ms) must finish
 *  before the optimistic save removes the row (no visual jump). */
export const REMOVE_MS = 200;

/** Row pop-in: `--animate-pop-in` is a 260 ms delay + 320 ms duration —
 *  clear the class after that, plus slack. */
export const ENTER_MS = 700;

/** Calendar sheet unmount: must cover `--animate-calendar-out` (250 ms)
 *  before the sheet unmounts. */
export const CALENDAR_EXIT_MS = 260;
