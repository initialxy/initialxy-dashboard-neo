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

/** Optimistic list-replace saves: the UI updates immediately, a failed PUT
 *  rolls back to the last server state and toasts (never silently drops). */
function DashboardProvider({ children }: { children: React.ReactNode }) {
  const [doc, setDoc] = React.useState<DashboardDoc | null>(null);
  const [status, setStatus] = React.useState<DashboardContextValue["status"]>("loading");

  const reload = React.useCallback(() => {
    setStatus("loading");
    void api.GET("/api/dashboard").then(({ data }) => {
      if (data) {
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

  const saveStocks = React.useCallback(
    (next: Stock[]) => {
      const before = doc;
      setDoc((prev) => (prev ? { ...prev, stocks: next } : prev));
      void api.PUT("/api/stocks", { body: next }).then(({ data }) => {
        if (data) {
          setDoc(data);
        } else {
          if (before) setDoc(before);
          toastSaveFailed("stocks");
        }
      });
    },
    [doc],
  );

  const saveTasks = React.useCallback(
    (next: Task[]) => {
      const before = doc;
      setDoc((prev) => (prev ? { ...prev, tasks: next } : prev));
      void api.PUT("/api/tasks", { body: next }).then(({ data }) => {
        if (data) {
          setDoc(data);
        } else {
          if (before) setDoc(before);
          toastSaveFailed("tasks");
        }
      });
    },
    [doc],
  );

  const value = React.useMemo<DashboardContextValue>(
    () => ({
      doc,
      status,
      reload,
      saveStocks,
      saveTasks,
      saveSettings: (settings) => {
        // optimistic like the list saves: the segmented control must reflect
        // the tap instantly — a failed PUT rolls back to the last server state
        const before = doc;
        setDoc((prev) => (prev ? { ...prev, settings } : prev));
        void api.PUT("/api/settings", { body: settings }).then(({ data }) => {
          if (data) {
            setDoc(data);
          } else {
            if (before) setDoc(before);
            toastSaveFailed("settings");
          }
        });
      },
      reprint: () => {
        void api.POST("/api/reprint").then(({ error }) => {
          if (error) toastPushFailed();
        });
      },
    }),
    [doc, status, reload, saveStocks, saveTasks],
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
