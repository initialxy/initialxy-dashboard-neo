// Data layer (TODO 6.4): the ONLY place the editor talks HTTP — every call
// goes through the typed openapi-fetch client (ARCH §5.1). No `fetch`
// anywhere else in the app.
import * as React from "react";

import type { components } from "@/api/schema";
import { api } from "@/api/client";
import { toastPushFailed, toastSaveFailed } from "@/components/toast";

type DashboardDoc = components["schemas"]["DashboardDoc"];
type Settings = components["schemas"]["Settings"];
type Stock = components["schemas"]["Stock"];
type Task = components["schemas"]["Task"];

interface DashboardContextValue {
  doc: DashboardDoc | null;
  /** "error" = boot fetch failed (unreachable Pi); the screen offers retry. */
  status: "loading" | "ready" | "error";
  reload: () => void;
  saveStocks: (stocks: Stock[]) => void;
  saveTasks: (tasks: Task[]) => void;
  saveSettings: (settings: Settings) => void;
  reprint: () => void;
}

const DashboardContext = React.createContext<DashboardContextValue | null>(null);

/** Optimistic saves: the UI updates immediately, a failed PUT rolls back to
 *  the latest server-known doc and toasts (never silently drops). One save
 *  path for stocks/tasks/settings (Q4.2). */
function DashboardProvider({ children }: { children: React.ReactNode }) {
  const [doc, setDoc] = React.useState<DashboardDoc | null>(null);
  const [status, setStatus] = React.useState<DashboardContextValue["status"]>("loading");
  // The last doc the server confirmed (boot fetch or successful PUT). The
  // rollback target — captured via ref so a failure rolls back to the
  // *latest* server-known state, not to a snapshot captured at render time
  // (two rapid saves used to be able to roll back past each other).
  const lastKnown = React.useRef<DashboardDoc | null>(null);

  const reload = React.useCallback(() => {
    setStatus("loading");
    void api.GET("/api/dashboard").then(({ data }) => {
      if (data) {
        lastKnown.current = data;
        setDoc(data);
        setStatus("ready");
      } else {
        setStatus("error");
      }
    });
  }, []);

  React.useEffect(() => {
    reload();
  }, [reload]);

  /** The one optimistic-save path: apply `patch` to the UI immediately, send
   *  `request`, and on failure roll the whole doc back to `lastKnown` (the
   *  latest server-confirmed state) and toast. `patch` is a functional
   *  updater so concurrent optimistic edits are never clobbered. */
  const optimisticSave = React.useCallback(
    (
      what: string,
      patch: (doc: DashboardDoc) => DashboardDoc,
      request: () => Promise<{ data?: DashboardDoc }>,
    ) => {
      setDoc((prev) => (prev ? patch(prev) : prev));
      void request().then(({ data }) => {
        if (data) {
          lastKnown.current = data;
          setDoc(data);
        } else {
          const known = lastKnown.current;
          if (known) setDoc(known);
          toastSaveFailed(what);
        }
      });
    },
    [],
  );

  const saveStocks = React.useCallback(
    (next: Stock[]) => {
      optimisticSave(
        "stocks",
        (d) => ({ ...d, stocks: next }),
        () => api.PUT("/api/stocks", { body: next }),
      );
    },
    [optimisticSave],
  );

  const saveTasks = React.useCallback(
    (next: Task[]) => {
      optimisticSave(
        "tasks",
        (d) => ({ ...d, tasks: next }),
        () => api.PUT("/api/tasks", { body: next }),
      );
    },
    [optimisticSave],
  );

  const saveSettings = React.useCallback(
    (settings: Settings) => {
      // the segmented control must reflect the tap instantly — a failed PUT
      // rolls back like every other save
      optimisticSave(
        "settings",
        (d) => ({ ...d, settings }),
        () => api.PUT("/api/settings", { body: settings }),
      );
    },
    [optimisticSave],
  );

  const value = React.useMemo<DashboardContextValue>(
    () => ({
      doc,
      status,
      reload,
      saveStocks,
      saveTasks,
      saveSettings,
      reprint: () => {
        void api.POST("/api/reprint").then(({ error }) => {
          if (error) toastPushFailed();
        });
      },
    }),
    [doc, status, reload, saveStocks, saveTasks, saveSettings],
  );

  return <DashboardContext.Provider value={value}>{children}</DashboardContext.Provider>;
}

function useDashboard(): DashboardContextValue {
  const ctx = React.useContext(DashboardContext);
  if (!ctx) throw new Error("useDashboard outside DashboardProvider");
  return ctx;
}

export { DashboardProvider, useDashboard };
export type { DashboardDoc, Settings, Stock, Task };
