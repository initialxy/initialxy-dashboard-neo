// Debounced ticker type-ahead over the typed client (TODO 6.4). The server
// caches search results (last 100, 12 h TTL) — the client just debounces.
import * as React from "react";

import { api } from "@/api/client";
import type { components } from "@/api/schema";

type SearchHit = components["schemas"]["SearchHit"];

interface TickerSearchState {
  hits: SearchHit[];
  loading: boolean;
}

function useTickerSearch(query: string, debounceMs = 300): TickerSearchState {
  const [state, setState] = React.useState<TickerSearchState>({ hits: [], loading: false });
  const requestRef = React.useRef(0);

  React.useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length === 0) {
      setState({ hits: [], loading: false });
      return;
    }
    setState((prev) => ({ ...prev, loading: true }));
    const ticket = ++requestRef.current;
    const timer = setTimeout(() => {
      void api.GET("/api/market/search", { params: { query: { q: trimmed } } }).then(({ data }) => {
        // stale response? (a newer query went out while we waited)
        if (ticket !== requestRef.current) return;
        setState({ hits: data ?? [], loading: false });
      });
    }, debounceMs);
    return () => {
      clearTimeout(timer);
    };
  }, [query, debounceMs]);

  return state;
}

export { useTickerSearch };
