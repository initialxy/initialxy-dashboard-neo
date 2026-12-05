// Screen 1 · Edit (TODO 6.5): stocks + tasks, dnd-kit reorder, delete,
// tap-to-edit, dimmed beyond-capacity rows. EDITOR_UI §5.
import * as React from "react";
import { useNavigate } from "react-router-dom";
import {
  DndContext,
  type DragEndEvent,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { Settings } from "lucide-react";

import { AppScreen } from "@/components/app-screen";
import { IconButton } from "@/components/icon-button";
import { cn } from "@/lib/utils";
import { SectionHeader } from "@/components/section-header";
import { StockCard } from "@/components/stock-card";
import { TaskRow } from "@/components/task-row";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDashboard } from "@/hooks/use-dashboard";
import { useQuotes } from "@/hooks/use-quotes";
import { todayISO } from "@/lib/date";
import { removeAt, removeWhere } from "@/lib/list-ops";

/** FR-3: hard board capacities — the board can't scroll. */
export const MAX_STOCKS = 4;
export const MAX_TASKS = 6;

/** list-motion timing (TODO N3.2): the shrink-out must finish before the
 *  optimistic save removes the row, and pop-in must outlive its 320 ms
 *  animation before the class is cleared. */
const REMOVE_MS = 200;
/** pop-in delay (260 ms) + duration (320 ms) + slack, before clearing. */
const ENTER_MS = 700;

/** Motion shell around one list row: a 1fr→0fr grid transition collapses the
 *  row's height on exit (the inner overflow clips it), so the list closes the
 *  gap smoothly instead of snapping. At rest the shell is layout-neutral. */
function ListRowShell({ exiting, children }: { exiting: boolean; children: React.ReactNode }) {
  return (
    <div
      className={cn(
        "grid transition-[grid-template-rows] duration-200 ease-out motion-reduce:transition-none",
        exiting ? "grid-rows-[0fr]" : "grid-rows-[1fr]",
      )}
    >
      <div className={cn("min-h-0", exiting && "overflow-hidden")}>
        <div className={cn(exiting && "pointer-events-none")}>{children}</div>
      </div>
    </div>
  );
}

interface SortableRowProps {
  id: string;
  children: (gripProps: React.ComponentProps<"span">) => React.ReactNode;
}

function SortableRow({ id, children }: SortableRowProps) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id });
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      {...attributes}
    >
      {children({ ...listeners, ...attributes })}
    </div>
  );
}

function EditScreen() {
  const navigate = useNavigate();
  const { doc, status, reload, saveStocks, saveTasks } = useDashboard();
  // hooks must run before the loading/error early returns below; quotes fetch
  // is a no-op while the document is absent.
  const stockSymbols = doc?.stocks?.map((s) => s.symbol) ?? [];
  const chartPeriod = doc?.settings?.chartPeriod ?? "1D";
  const quotes = useQuotes(stockSymbols, chartPeriod);
  const sensors = useSensors(
    // 8 px before drag starts, so a tap still opens the editor
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
  );

  // --- list motion (TODO N3.2) -------------------------------------------------
  // pop-in: keys that appear while the list GROWS (a delete/reorder changes
  // keys without growing, which must not animate).
  const stocks = doc?.stocks ?? [];
  const tasks = doc?.tasks ?? [];
  const stockKeys = stocks.map((s) => s.symbol);
  // task identity is positional (the contract has no ids): index + title
  const taskKeys = tasks.map((t, i) => `${String(i)}:${t.title}`);
  const seenRef = React.useRef<{
    stocks: Set<string> | null;
    tasks: Set<string> | null;
    stockLen: number;
    taskLen: number;
  }>({ stocks: null, tasks: null, stockLen: 0, taskLen: 0 });
  const [enteringKeys, setEnteringKeys] = React.useState<ReadonlySet<string>>(() => new Set());
  const [exitingKeys, setExitingKeys] = React.useState<ReadonlySet<string>>(() => new Set());
  const stockSig = stockKeys.join("\u0001");
  const taskSig = taskKeys.join("\u0001");

  React.useEffect(() => {
    if (!doc) return; // first materialisation of the list is not an "add"
    const seen = seenRef.current;
    const entering = new Set<string>();
    if (seen.stocks === null) {
      seen.stocks = new Set(stockKeys);
    } else if (stockKeys.length > seen.stockLen) {
      for (const k of stockKeys) {
        if (!seen.stocks.has(k)) entering.add(`stock:${k}`);
      }
    }
    seen.stocks = new Set(stockKeys);
    seen.stockLen = stockKeys.length;
    if (seen.tasks === null) {
      seen.tasks = new Set(taskKeys);
    } else if (taskKeys.length > seen.taskLen) {
      for (const k of taskKeys) {
        if (!seen.tasks.has(k)) entering.add(`task:${k}`);
      }
    }
    seen.tasks = new Set(taskKeys);
    seen.taskLen = taskKeys.length;
    // Only touch enteringKeys when there is something NEW: the optimistic
    // setDoc fires this effect, then the PUT's server echo fires it again —
    // a blanket `setEnteringKeys(empty)` on that second run would wipe the
    // pop-in mid-flight. One-shot timer, no cleanup (a late setState on an
    // unmounted list is a no-op).
    if (entering.size === 0) return;
    setEnteringKeys(entering);
    window.setTimeout(() => {
      setEnteringKeys((prev) => {
        const next = new Set(prev);
        for (const k of entering) next.delete(k);
        return next;
      });
    }, ENTER_MS);
    // stockSig/taskSig are the join-signatures of the key arrays above —
    // stable primitive deps so the effect only fires when identities change.
  }, [doc, stockSig, taskSig]);

  // shrink-out plays on the row first; the optimistic save fires after, so
  // the removal lands on an already-collapsed row (no visual jump).
  const docRef = React.useRef(doc);
  React.useEffect(() => {
    docRef.current = doc;
  }, [doc]);
  const removeWithExit = React.useCallback((exitKey: string, commit: () => void) => {
    setExitingKeys((prev) => (prev.has(exitKey) ? prev : new Set(prev).add(exitKey)));
    window.setTimeout(() => {
      commit();
      setExitingKeys((prev) => {
        const next = new Set(prev);
        next.delete(exitKey);
        return next;
      });
    }, REMOVE_MS);
  }, []);
  const deleteStock = React.useCallback(
    (symbol: string) => {
      removeWithExit(`stock:${symbol}`, () => {
        const cur = docRef.current?.stocks ?? [];
        saveStocks(removeWhere(cur, (s) => s.symbol === symbol));
      });
    },
    [removeWithExit, saveStocks],
  );
  const deleteTask = React.useCallback(
    (exitKey: string, index: number) => {
      removeWithExit(exitKey, () => {
        const cur = docRef.current?.tasks ?? [];
        saveTasks(removeAt(cur, index));
      });
    },
    [removeWithExit, saveTasks],
  );

  if (status === "loading") {
    return (
      <AppScreen title="Dashboard">
        <div className="flex flex-col gap-3 pt-2">
          <Skeleton className="h-21 rounded-2xl" />
          <Skeleton className="h-21 rounded-2xl" />
          <Skeleton className="h-21 rounded-2xl" />
        </div>
      </AppScreen>
    );
  }
  if (status === "error" || !doc) {
    return (
      <AppScreen title="Dashboard">
        <div className="flex flex-col items-center gap-4 pt-16 text-center">
          <p className="text-body text-secondary-foreground">
            Can&apos;t reach the dashboard. Is the Pi on and the service running?
          </p>
          <Button variant="elevated" size="xl" onClick={reload}>
            Retry
          </Button>
        </div>
      </AppScreen>
    );
  }

  // the generated contract marks defaulted list fields optional — normalised
  // above (before the early returns, for the motion hooks)
  const today = todayISO();

  const onStockDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = stocks.findIndex((s) => s.symbol === active.id);
    const newIndex = stocks.findIndex((s) => s.symbol === over.id);
    if (oldIndex < 0 || newIndex < 0) return;
    saveStocks(arrayMove(stocks, oldIndex, newIndex));
  };

  const onTaskDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = tasks.findIndex((_, i) => `task-${String(i)}` === active.id);
    const newIndex = tasks.findIndex((_, i) => `task-${String(i)}` === over.id);
    if (oldIndex < 0 || newIndex < 0) return;
    saveTasks(arrayMove(tasks, oldIndex, newIndex));
  };

  return (
    <AppScreen
      title="Dashboard"
      trailing={
        <IconButton
          aria-label="Settings"
          onClick={() => {
            void navigate("/settings");
          }}
        >
          <Settings aria-hidden />
        </IconButton>
      }
      footer={
        <>
          <Button
            variant="elevated"
            size="xl"
            className="flex-1"
            onClick={() => {
              void navigate("/stock/new");
            }}
          >
            ＋ Stock
          </Button>
          <Button
            variant="default"
            size="xl"
            className="flex-1 shadow-accent"
            onClick={() => {
              void navigate("/task/new");
            }}
          >
            ＋ Task
          </Button>
        </>
      }
    >
      <SectionHeader
        label="Stocks"
        count={stocks.length}
        max={MAX_STOCKS}
        onAdd={() => {
          void navigate("/stock/new");
        }}
      />
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onStockDragEnd}>
        <SortableContext items={stocks.map((s) => s.symbol)} strategy={verticalListSortingStrategy}>
          {stocks.map((stock, index) => {
            const exitKey = `stock:${stock.symbol}`;
            const exiting = exitingKeys.has(exitKey);
            return (
              <ListRowShell key={stock.symbol} exiting={exiting}>
                <div
                  className={cn(
                    exiting && "animate-shrink-out motion-reduce:animate-none",
                    !exiting &&
                      enteringKeys.has(exitKey) &&
                      "animate-pop-in motion-reduce:animate-none",
                  )}
                >
                  <SortableRow id={stock.symbol}>
                    {(grip) => (
                      <StockCard
                        symbol={stock.symbol}
                        price={quotes[stock.symbol]?.price ?? undefined}
                        history={quotes[stock.symbol]?.history ?? undefined}
                        changePercent={quotes[stock.symbol]?.changePercent ?? undefined}
                        muted={index >= MAX_STOCKS}
                        grip={grip}
                        onDelete={() => {
                          deleteStock(stock.symbol);
                        }}
                        onOpen={() => {
                          void navigate(`/stock/${encodeURIComponent(stock.symbol)}`);
                        }}
                      />
                    )}
                  </SortableRow>
                </div>
              </ListRowShell>
            );
          })}
        </SortableContext>
      </DndContext>

      <SectionHeader
        label="Tasks"
        count={tasks.length}
        max={MAX_TASKS}
        onAdd={() => {
          void navigate("/task/new");
        }}
      />
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onTaskDragEnd}>
        <SortableContext
          items={tasks.map((_, i) => `task-${String(i)}`)}
          strategy={verticalListSortingStrategy}
        >
          {tasks.map((task, index) => {
            const rowId = `task-${String(index)}`;
            const exitKey = `task:${String(index)}:${task.title}`;
            const exiting = exitingKeys.has(exitKey);
            return (
              <ListRowShell key={`${rowId}-${task.title}`} exiting={exiting}>
                <div
                  className={cn(
                    exiting && "animate-shrink-out motion-reduce:animate-none",
                    !exiting &&
                      enteringKeys.has(exitKey) &&
                      "animate-pop-in motion-reduce:animate-none",
                  )}
                >
                  <SortableRow id={rowId}>
                    {(grip) => (
                      <TaskRow
                        title={task.title}
                        due={task.due ?? null}
                        todayISO={today}
                        muted={index >= MAX_TASKS}
                        grip={grip}
                        onDelete={() => {
                          deleteTask(exitKey, index);
                        }}
                        onOpen={() => {
                          void navigate(`/task/${String(index)}`);
                        }}
                      />
                    )}
                  </SortableRow>
                </div>
              </ListRowShell>
            );
          })}
        </SortableContext>
      </DndContext>
    </AppScreen>
  );
}

export { EditScreen };
