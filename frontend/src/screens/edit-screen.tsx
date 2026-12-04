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
import { SectionHeader } from "@/components/section-header";
import { StockCard } from "@/components/stock-card";
import { TaskRow } from "@/components/task-row";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDashboard } from "@/hooks/use-dashboard";
import { useQuotes } from "@/hooks/use-quotes";
import { todayISO } from "@/lib/date";

/** FR-3: hard board capacities — the board can't scroll. */
export const MAX_STOCKS = 4;
export const MAX_TASKS = 6;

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

  // the generated contract marks defaulted list fields optional — normalise once
  const stocks = doc.stocks ?? [];
  const tasks = doc.tasks ?? [];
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
          {stocks.map((stock, index) => (
            <SortableRow key={stock.symbol} id={stock.symbol}>
              {(grip) => (
                <StockCard
                  symbol={stock.symbol}
                  price={quotes[stock.symbol]?.price ?? undefined}
                  history={quotes[stock.symbol]?.history ?? undefined}
                  changePercent={quotes[stock.symbol]?.changePercent ?? undefined}
                  muted={index >= MAX_STOCKS}
                  grip={grip}
                  onDelete={() => {
                    saveStocks(stocks.filter((s) => s.symbol !== stock.symbol));
                  }}
                  onOpen={() => {
                    void navigate(`/stock/${encodeURIComponent(stock.symbol)}`);
                  }}
                />
              )}
            </SortableRow>
          ))}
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
          {tasks.map((task, index) => (
            <SortableRow key={`task-${String(index)}-${task.title}`} id={`task-${String(index)}`}>
              {(grip) => (
                <TaskRow
                  title={task.title}
                  due={task.due ?? null}
                  todayISO={today}
                  muted={index >= MAX_TASKS}
                  grip={grip}
                  onDelete={() => {
                    saveTasks(tasks.filter((_, i) => i !== index));
                  }}
                  onOpen={() => {
                    void navigate(`/task/${String(index)}`);
                  }}
                />
              )}
            </SortableRow>
          ))}
        </SortableContext>
      </DndContext>
    </AppScreen>
  );
}

export { EditScreen };
