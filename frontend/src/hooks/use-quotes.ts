// Quotes for the edit screen's stock rows (price / change / sparkline —
// mock screen 1). Server owns the fetch discipline; this hook just re-reads
// GET /api/quotes when the symbol set or chart period changes.
import * as React from "react";

import type { components } from "@/api/schema";
import { api } from "@/api/client";

type StockQuote = components["schemas"]["StockQuote"];

function useQuotes(symbols: string[], period: string): Record<string, StockQuote> {
  const [quotes, setQuotes] = React.useState<Record<string, StockQuote>>({});
  const key = `${period}|${symbols.join(",")}`;

  React.useEffect(() => {
    if (symbols.length === 0) {
      setQuotes({});
      return;
    }
    let stale = false;
    void api.GET("/api/quotes").then(({ data }) => {
      if (stale || !data) return;
      const map: Record<string, StockQuote> = {};
      for (const quote of data) map[quote.symbol] = quote;
      setQuotes(map);
    });
    return () => {
      stale = true;
    };
    // symbols/period are captured via `key` on purpose — array identity churn
    // must not refetch.
    // Q6.1 exemption: `key` fully encodes symbols + period; depending on the
    // arrays themselves would refetch on every parent re-render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return quotes;
}

export { useQuotes };
