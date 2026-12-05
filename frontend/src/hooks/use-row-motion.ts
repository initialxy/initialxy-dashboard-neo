// List-row enter/exit motion (Q4.5): one implementation serving both the
// stocks and tasks lists, with ONE row-id scheme — `stock:<symbol>` /
// `task:<index>` — used for the React key, the dnd id and the enter/exit
// bookkeeping (edit-screen used to hand-roll three id schemes and duplicate
// the state machine per list).
import * as React from "react";

import { ENTER_MS, REMOVE_MS } from "@/lib/motion";

interface RowMotion {
  /** Row ids currently playing the shrink-out. */
  exiting: ReadonlySet<string>;
  /** Row ids currently playing the pop-in. */
  entering: ReadonlySet<string>;
  /** Mark `rowId` exiting; `commit` runs after the shrink-out — the
   *  optimistic save fires there so the removal lands on an already
   *  collapsed row (no visual jump). */
  removeWithExit: (rowId: string, commit: () => void) => void;
}

/** Join signature of the id arrays — stable primitive deps so the effect
 *  only fires when row identities actually change. */
function sig(ids: string[]): string {
  return ids.join("\u0001");
}

/** `ready` gates the first materialisation of the lists: the initial fill
 *  is not an "add" and must not animate. */
function useRowMotion(ready: boolean, stockIds: string[], taskIds: string[]): RowMotion {
  const [entering, setEntering] = React.useState<ReadonlySet<string>>(() => new Set());
  const [exiting, setExiting] = React.useState<ReadonlySet<string>>(() => new Set());
  // ids seen last render + lengths, per list — an "add" is a growth whose
  // new ids weren't seen before (a delete/reorder changes ids without
  // growing, which must not animate).
  const seen = React.useRef<{
    stocks: Set<string> | null;
    tasks: Set<string> | null;
    stockLen: number;
    taskLen: number;
  }>({ stocks: null, tasks: null, stockLen: 0, taskLen: 0 });

  const stockSig = sig(stockIds);
  const taskSig = sig(taskIds);

  React.useEffect(() => {
    if (!ready) return;
    const s = seen.current;
    const fresh = new Set<string>();
    if (s.stocks === null) {
      s.stocks = new Set(stockIds);
    } else if (stockIds.length > s.stockLen) {
      for (const id of stockIds) {
        if (!s.stocks.has(id)) fresh.add(id);
      }
    }
    s.stocks = new Set(stockIds);
    s.stockLen = stockIds.length;
    if (s.tasks === null) {
      s.tasks = new Set(taskIds);
    } else if (taskIds.length > s.taskLen) {
      for (const id of taskIds) {
        if (!s.tasks.has(id)) fresh.add(id);
      }
    }
    s.tasks = new Set(taskIds);
    s.taskLen = taskIds.length;
    // Only touch `entering` when there is something NEW: the optimistic
    // setDoc fires this effect, then the PUT's server echo fires it again —
    // a blanket clear on that second run would wipe the pop-in mid-flight.
    // One-shot timer, no cleanup (a late setState on an unmounted list is
    // a no-op).
    if (fresh.size === 0) return;
    setEntering(fresh);
    window.setTimeout(() => {
      setEntering((prev) => {
        const next = new Set(prev);
        for (const id of fresh) next.delete(id);
        return next;
      });
    }, ENTER_MS);
    // stockSig/taskSig are the join-signatures of the id arrays — stable
    // primitive deps so the effect only fires when identities change.
    // Q6.1 exemption: the sigs fully encode both id arrays; listing the
    // arrays would fire this effect on every render (fresh array identity).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, stockSig, taskSig]);

  const removeWithExit = React.useCallback((rowId: string, commit: () => void) => {
    setExiting((prev) => (prev.has(rowId) ? prev : new Set(prev).add(rowId)));
    window.setTimeout(() => {
      commit();
      setExiting((prev) => {
        const next = new Set(prev);
        next.delete(rowId);
        return next;
      });
    }, REMOVE_MS);
  }, []);

  return React.useMemo(
    () => ({ exiting, entering, removeWithExit }),
    [exiting, entering, removeWithExit],
  );
}

export { useRowMotion };
export type { RowMotion };
