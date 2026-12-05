// Screen 4 · Add/Edit task (TODO 6.5): title composer, due-date chips,
// calendar. Same component pre-populated in edit mode (tasks are identified
// by list position — the contract has no task ids). EDITOR_UI §5.
import * as React from "react";
import { useNavigate, useParams } from "react-router-dom";

import { AppScreen } from "@/components/app-screen";
import { BackButton } from "@/components/back-button";
import { CapacityWarning } from "@/components/capacity-warning";
import { cn } from "@/lib/utils";
import { SegmentedControl } from "@/components/segmented-control";
import { SectionHeader } from "@/components/section-header";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Textarea } from "@/components/ui/textarea";
import { useDashboard } from "@/hooks/use-dashboard";
import type { Task } from "@/hooks/use-dashboard";
import { Skeleton } from "@/components/ui/skeleton";
import { useDeferredFocus } from "@/hooks/use-deferred-focus";
import { todayISO } from "@/lib/date";
import { MAX_TASKS } from "@/screens/edit-screen";

type DueChoice = "none" | "today" | "pick";

function dueToChoice(due: string | null | undefined): DueChoice {
  if (due === null || due === undefined) return "none";
  return due === todayISO() ? "today" : "pick";
}

/** Wrapper: the document boots asynchronously, so the editor mounts only
 *  once it exists — `key` resets state between add and edit visits. */
function TaskScreen() {
  const { doc, saveTasks } = useDashboard();
  const params = useParams<{ id?: string }>();
  if (!doc) {
    return (
      <AppScreen title="Task" leading={<BackButton />}>
        <div className="pt-2">
          <Skeleton className="h-18 rounded-lg" />
        </div>
      </AppScreen>
    );
  }
  return (
    <TaskEditor
      key={params.id ?? "new"}
      tasks={doc.tasks ?? []}
      index={params.id !== undefined ? Number(params.id) : -1}
      saveTasks={saveTasks}
    />
  );
}

interface TaskEditorProps {
  tasks: Task[];
  /** -1 = add mode; otherwise the list position being edited. */
  index: number;
  saveTasks: (next: Task[]) => void;
}

function TaskEditor({ tasks, index, saveTasks }: TaskEditorProps) {
  const navigate = useNavigate();
  const editing = index >= 0;
  const existing = tasks[index];

  const titleRef = useDeferredFocus<HTMLTextAreaElement>();
  const [title, setTitle] = React.useState(existing?.title ?? "");
  const [choice, setChoice] = React.useState<DueChoice>(dueToChoice(existing?.due));
  const [picked, setPicked] = React.useState<Date | undefined>(
    existing?.due ? new Date(`${existing.due}T00:00:00`) : undefined,
  );

  // Calendar motion (TODO N3.3): "No date" keeps the card mounted through the
  // slide-out-to-top animation, then unmounts it (space collapses at that
  // point — the slide itself glides over the controls above, iOS-sheet style).
  const calWanted = choice !== "none";
  const [calMounted, setCalMounted] = React.useState(calWanted);
  const [calExiting, setCalExiting] = React.useState(false);
  React.useEffect(() => {
    if (calWanted) {
      setCalMounted(true);
      setCalExiting(false);
      return;
    }
    if (!calMounted) return;
    setCalExiting(true);
    const timer = window.setTimeout(() => {
      setCalMounted(false);
      setCalExiting(false);
    }, 260);
    return () => {
      window.clearTimeout(timer);
    };
  }, [calWanted, calMounted]);

  const atCapacity = tasks.length >= MAX_TASKS && !editing;

  const due: string | null =
    choice === "none"
      ? null
      : choice === "today"
        ? todayISO()
        : (picked?.toLocaleDateString("en-CA") ?? null);

  const save = () => {
    const trimmed = title.trim();
    if (!trimmed) return;
    const next =
      editing && existing
        ? tasks.map((t, i) => (i === index ? { title: trimmed, due } : t))
        : [...tasks, { title: trimmed, due }];
    saveTasks(next);
    void navigate("/");
  };

  return (
    <AppScreen
      title={editing ? "Edit Task" : "Add Task"}
      leading={<BackButton />}
      trailing={
        <button
          type="button"
          className="press text-title font-semibold text-primary"
          onClick={() => {
            void navigate("/");
          }}
        >
          Cancel
        </button>
      }
      footer={
        <Button
          variant="default"
          size="xl"
          className="w-full shadow-accent"
          disabled={title.trim().length === 0}
          onClick={save}
        >
          {editing ? "Save Task" : "Add Task"}
        </Button>
      }
    >
      <Textarea
        value={title}
        onChange={(event) => {
          setTitle(event.target.value);
        }}
        placeholder="What to do..."
        ref={titleRef}
        // text-(length:--text-input) forces the font-size reading: bare
        // text-input collides with --color-input (Tailwind picks the color).
        className="min-h-18 rounded-lg border-transparent bg-card p-4 text-(length:--text-input) font-semibold shadow-card"
      />

      {atCapacity ? (
        <div className="mt-3">
          <CapacityWarning kind="tasks" count={tasks.length} max={MAX_TASKS} />
        </div>
      ) : null}

      <SectionHeader label="Due date" />
      <SegmentedControl
        variant="chips"
        value={choice}
        onChange={(next) => {
          setChoice(next);
          if (next === "pick" && !picked) setPicked(new Date());
        }}
        options={[
          { value: "none", label: "No date" },
          { value: "today", label: "Today" },
          { value: "pick", label: "Pick a date" },
        ]}
      />

      {/* Mock: the calendar stays visible for "Today" too — the selection
          just moves to today's date; clicking any day switches to "pick".
          The clip wrapper (overflow-hidden) makes the card slide in from
          BEHIND its top edge instead of gliding over the controls above
          (owner feedback — the overlap read as weird). The card's 6 %-alpha
          shadow loses a few px at the clip boundary; invisible in practice. */}
      {calMounted ? (
        <div className="mt-3 overflow-hidden">
          <div
            className={cn(
              calExiting
                ? "animate-calendar-out motion-reduce:animate-none"
                : "animate-calendar-in motion-reduce:animate-none",
            )}
          >
            <div className="rounded-lg bg-card p-4 pb-3 shadow-card">
              <Calendar
                mode="single"
                selected={choice === "today" ? new Date() : picked}
                onSelect={(date) => {
                  setPicked(date);
                  setChoice("pick");
                }}
                className="w-full bg-transparent p-0 [--cell-size:--spacing(8)]"
                classNames={{
                  // mock: bold month title left, both chevrons grouped right
                  month_caption:
                    "flex h-(--cell-size) w-full items-center justify-start pr-16 pl-1",
                  caption_label: "text-body font-bold",
                  nav: "absolute inset-x-0 top-0 flex w-full items-center justify-end gap-1",
                }}
              />
            </div>
          </div>
        </div>
      ) : null}
    </AppScreen>
  );
}

export { TaskScreen };
