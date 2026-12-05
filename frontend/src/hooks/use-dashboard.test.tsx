import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DashboardProvider, useDashboard } from "@/hooks/use-dashboard";

const { apiMock, saveFailed, pushFailed } = vi.hoisted(() => ({
  apiMock: { GET: vi.fn(), PUT: vi.fn(), POST: vi.fn() },
  saveFailed: vi.fn(),
  pushFailed: vi.fn(),
}));
vi.mock("@/api/client", () => ({ api: apiMock }));
vi.mock("@/components/toast", () => ({
  toastSaveFailed: saveFailed,
  toastPushFailed: pushFailed,
}));

interface Doc {
  version: number;
  stocks: { symbol: string }[];
  tasks: unknown[];
  settings: { clockFormat: string; chartPeriod: string };
}

const doc0: Doc = {
  version: 1,
  stocks: [],
  tasks: [],
  settings: { clockFormat: "24h", chartPeriod: "1D" },
};

function renderDashboard() {
  return renderHook(() => useDashboard(), { wrapper: DashboardProvider });
}

/** Flush the boot fetch (GET resolves, state commits). */
async function boot() {
  await act(async () => {
    await Promise.resolve();
    // microtasks from the initial GET
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  apiMock.GET.mockResolvedValue({ data: doc0 });
});

describe("use-dashboard (optimistic saves, Q4.2/Q4.3)", () => {
  it("boots to ready with the server doc", async () => {
    const { result } = renderDashboard();
    await boot();
    expect(result.current.status).toBe("ready");
    expect(result.current.doc).toEqual(doc0);
  });

  it("applies the save optimistically and adopts the server echo", async () => {
    const { result } = renderDashboard();
    await boot();
    const echo: Doc = { ...doc0, stocks: [{ symbol: "SPY" }] };
    apiMock.PUT.mockResolvedValue({ data: echo });

    act(() => {
      result.current.saveStocks([{ symbol: "SPY" }]);
    });
    // optimistic: visible before the PUT resolves
    expect(result.current.doc?.stocks).toEqual([{ symbol: "SPY" }]);
    expect(apiMock.PUT).toHaveBeenCalledWith("/api/stocks", { body: [{ symbol: "SPY" }] });

    await act(async () => {
      await Promise.resolve();
      // PUT echo settles
    });
    expect(result.current.doc).toEqual(echo);
    expect(saveFailed).not.toHaveBeenCalled();
  });

  it("rolls back and toasts when the save fails", async () => {
    const { result } = renderDashboard();
    await boot();
    apiMock.PUT.mockResolvedValue({ error: new Error("down") });

    act(() => {
      result.current.saveStocks([{ symbol: "SPY" }]);
    });
    await act(async () => {
      await Promise.resolve();
      // failed PUT settles
    });
    expect(result.current.doc).toEqual(doc0);
    expect(saveFailed).toHaveBeenCalledWith("stocks");
  });

  it("rapid double-save: a late failure rolls back to the LATEST server-known state", async () => {
    // The Q4.2 regression: the old render-time `before = doc` capture could
    // roll save #1's failure back past save #2's successful echo.
    const { result } = renderDashboard();
    await boot();

    let resolveFirst: (v: { error?: Error }) => void = () => undefined;
    const firstPut = new Promise<{ error?: Error }>((res) => {
      resolveFirst = res;
    });
    apiMock.PUT.mockReturnValueOnce(firstPut); // save #1 hangs
    const echo2: Doc = { ...doc0, stocks: [{ symbol: "A" }, { symbol: "B" }] };
    apiMock.PUT.mockResolvedValue({ data: echo2 }); // save #2 succeeds

    act(() => {
      result.current.saveStocks([{ symbol: "A" }]);
    });
    act(() => {
      result.current.saveStocks([{ symbol: "A" }, { symbol: "B" }]);
    });
    await act(async () => {
      await Promise.resolve();
      // save #2's echo settles; save #1 still pending
    });
    expect(result.current.doc?.stocks).toEqual([{ symbol: "A" }, { symbol: "B" }]);

    await act(async () => {
      await Promise.resolve();
      resolveFirst({ error: new Error("down") });
    });
    // rollback target is the latest server-known doc (echo2), not a stale snapshot
    expect(result.current.doc?.stocks).toEqual([{ symbol: "A" }, { symbol: "B" }]);
    expect(saveFailed).toHaveBeenCalledWith("stocks");
  });

  it("toasts on push failure", async () => {
    const { result } = renderDashboard();
    await boot();
    apiMock.POST.mockResolvedValue({ error: new Error("down") });
    act(() => {
      result.current.reprint();
    });
    await act(async () => {
      await Promise.resolve();
      // POST settles
    });
    expect(pushFailed).toHaveBeenCalledTimes(1);
  });
});
