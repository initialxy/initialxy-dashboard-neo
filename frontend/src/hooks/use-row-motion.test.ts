import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useRowMotion } from "@/hooks/use-row-motion";

interface Props {
  ready: boolean;
  stocks: string[];
  tasks: string[];
}

function renderMotion(initial: Partial<Props> = {}) {
  return renderHook(({ ready, stocks, tasks }: Props) => useRowMotion(ready, stocks, tasks), {
    initialProps: { ready: true, stocks: [], tasks: [], ...initial },
  });
}

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("useRowMotion", () => {
  it("does not animate the initial fill (ready flips on)", () => {
    const { result, rerender } = renderHook(
      ({ ready, stocks, tasks }: Props) => useRowMotion(ready, stocks, tasks),
      {
        initialProps: { ready: false, stocks: [] as string[], tasks: [] as string[] },
      },
    );
    act(() => {
      rerender({ ready: true, stocks: ["stock:AAPL"], tasks: ["task:0"] });
    });
    expect(result.current.entering.size).toBe(0);
    expect(result.current.exiting.size).toBe(0);
  });

  it("marks ids that appear while the list grows, then clears after ENTER_MS", () => {
    const { result, rerender } = renderMotion({ stocks: ["stock:A"], tasks: [] });
    act(() => {
      rerender({ ready: true, stocks: ["stock:A", "stock:B"], tasks: [] });
    });
    expect(result.current.entering.has("stock:B")).toBe(true);
    expect(result.current.entering.has("stock:A")).toBe(false);
    act(() => {
      vi.advanceTimersByTime(700);
    });
    expect(result.current.entering.size).toBe(0);
  });

  it("does not animate a reorder (keys change, length does not grow)", () => {
    const { result, rerender } = renderMotion({ stocks: ["stock:A", "stock:B"], tasks: [] });
    act(() => {
      rerender({ ready: true, stocks: ["stock:B", "stock:A"], tasks: [] });
    });
    expect(result.current.entering.size).toBe(0);
  });

  it("plays the shrink-out before committing, then clears the exit", () => {
    const commit = vi.fn();
    const { result } = renderMotion();
    act(() => {
      result.current.removeWithExit("task:0", commit);
    });
    expect(result.current.exiting.has("task:0")).toBe(true);
    expect(commit).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(commit).toHaveBeenCalledTimes(1);
    expect(result.current.exiting.has("task:0")).toBe(false);
  });

  it("exit and enter can coexist on different rows", () => {
    const { result, rerender } = renderMotion({ stocks: ["stock:A", "stock:B"], tasks: [] });
    act(() => {
      result.current.removeWithExit("stock:A", () => undefined);
    });
    act(() => {
      rerender({ ready: true, stocks: ["stock:A", "stock:B", "stock:C"], tasks: [] });
    });
    expect(result.current.exiting.has("stock:A")).toBe(true);
    expect(result.current.entering.has("stock:C")).toBe(true);
  });
});
