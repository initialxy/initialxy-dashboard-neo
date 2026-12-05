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
import { useRowMotion } from "@/hooks/use-row-motion";
import { MAX_STOCKS, MAX_TASKS } from "@/lib/board";
import { todayISO } from "@/lib/date";
import { removeAt, removeWhere } from "@/lib/list-ops";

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
      {/* Q4.5: attributes live on the sortable node only — spreading them on
          the grip too duplicated role/aria on two elements. */}
      {children({ ...listeners })}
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

  // --- list motion (TODO N3.2, Q4.5) ------------------------------------------
  // One row-id scheme (`stock:<symbol>` / `task:<index>`) drives the React
  // keys, the dnd ids and the enter/exit bookkeeping; the state machine
  // itself lives in useRowMotion (one implementation, both lists).
  const stocks = doc?.stocks ?? [];
  const tasks = doc?.tasks ?? [];
  const stockRowIds = stocks.map((s) => `stock:${s.symbol}`);
  // task identity is positional (the contract has no ids)
  const taskRowIds = tasks.map((_, i) => `task:${String(i)}`);
  const {
    exiting: exitingKeys,
    entering: enteringKeys,
    removeWithExit,
  } = useRowMotion(doc !== null, stockRowIds, taskRowIds);

  // shrink-out plays on the row first; the optimistic save fires after, so
  // the removal lands on an already-collapsed row (no visual jump). The
  // commits read the latest doc, not a render-time snapshot.
  const docRef = React.useRef(doc);
  React.useEffect(() => {
    docRef.current = doc;
  }, [doc]);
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
    (index: number) => {
      removeWithExit(`task:${String(index)}`, () => {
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
    const oldIndex = stocks.findIndex((s) => `stock:${s.symbol}` === active.id);
    const newIndex = stocks.findIndex((s) => `stock:${s.symbol}` === over.id);
    if (oldIndex < 0 || newIndex < 0) return;
    saveStocks(arrayMove(stocks, oldIndex, newIndex));
  };

  const onTaskDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const oldIndex = taskRowIds.findIndex((id) => id === active.id);
    const newIndex = taskRowIds.findIndex((id) => id === over.id);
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
        <SortableContext items={stockRowIds} strategy={verticalListSortingStrategy}>
          {stocks.map((stock, index) => {
            const rowId = `stock:${stock.symbol}`;
            const exiting = exitingKeys.has(rowId);
            return (
              <ListRowShell key={rowId} exiting={exiting}>
                <div
                  className={cn(
                    exiting && "animate-shrink-out motion-reduce:animate-none",
                    !exiting &&
                      enteringKeys.has(rowId) &&
                      "animate-pop-in motion-reduce:animate-none",
                  )}
                >
                  <SortableRow id={rowId}>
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
        <SortableContext items={taskRowIds} strategy={verticalListSortingStrategy}>
          {tasks.map((task, index) => {
            const rowId = `task:${String(index)}`;
            const exiting = exitingKeys.has(rowId);
            return (
              <ListRowShell key={rowId} exiting={exiting}>
                <div
                  className={cn(
                    exiting && "animate-shrink-out motion-reduce:animate-none",
                    !exiting &&
                      enteringKeys.has(rowId) &&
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
                          deleteTask(index);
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
