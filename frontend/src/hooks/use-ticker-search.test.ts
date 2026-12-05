import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useTickerSearch } from "@/hooks/use-ticker-search";

const { apiMock } = vi.hoisted(() => ({ apiMock: { GET: vi.fn() } }));
vi.mock("@/api/client", () => ({ api: apiMock }));

interface Hit {
  symbol: string;
  name: string;
  exchange: string;
}

const hit: Hit = { symbol: "AAPL", name: "Apple Inc.", exchange: "NMS" };

beforeEach(() => {
  vi.useFakeTimers();
  apiMock.GET.mockReset();
  apiMock.GET.mockResolvedValue({ data: [] });
});

describe("useTickerSearch", () => {
  it("empty query: no request, no hits", () => {
    const { result, rerender } = renderHook(({ q }: { q: string }) => useTickerSearch(q), {
      initialProps: { q: "" },
    });
    act(() => {
      rerender({ q: "   " });
    });
    expect(apiMock.GET).not.toHaveBeenCalled();
    expect(result.current.hits).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it("debounces: no request before debounceMs, one trimmed request after", () => {
    renderHook(({ q }: { q: string }) => useTickerSearch(q, 300), {
      initialProps: { q: "  AAP" },
    });
    act(() => {
      vi.advanceTimersByTime(299);
    });
    expect(apiMock.GET).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(apiMock.GET).toHaveBeenCalledTimes(1);
    expect(apiMock.GET).toHaveBeenCalledWith("/api/market/search", {
      params: { query: { q: "AAP" } },
    });
  });

  it("discards stale responses (a newer query wins)", async () => {
    let resolveOld: (v: { data: Hit[] }) => void = () => undefined;
    const oldPromise = new Promise<{ data: Hit[] }>((res) => {
      resolveOld = res;
    });
    apiMock.GET.mockReturnValueOnce(oldPromise);

    const { result, rerender } = renderHook(({ q }: { q: string }) => useTickerSearch(q, 300), {
      initialProps: { q: "old" },
    });
    act(() => {
      vi.advanceTimersByTime(300); // fires request #1 (ticket 1)
    });

    apiMock.GET.mockResolvedValueOnce({ data: [hit] });
    act(() => {
      rerender({ q: "new" });
    });
    act(() => {
      vi.advanceTimersByTime(300); // fires request #2 (ticket 2)
    });

    await act(async () => {
      await Promise.resolve();
      // let request #2's resolved promise settle
    });
    expect(result.current.hits).toEqual([hit]);
    expect(result.current.loading).toBe(false);

    await act(async () => {
      await Promise.resolve();
      resolveOld({ data: [{ symbol: "OLD", name: "Old Co.", exchange: "X" }] });
    });
    // the stale ticket's response is discarded
    expect(result.current.hits).toEqual([hit]);
  });
});
