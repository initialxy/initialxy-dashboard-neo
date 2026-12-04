// Screen 3 · Add/Edit stock (TODO 6.5): one component, pre-populated in
// edit mode (mock's own note). Search bar → CapacityWarning → RESULTS list —
// the mock's vertical flow; results are separate list rows, not a dropdown.
// EDITOR_UI §5.
import * as React from "react";
import { useNavigate, useParams } from "react-router-dom";

import { AppScreen } from "@/components/app-screen";
import { BackButton } from "@/components/back-button";
import { CapacityWarning } from "@/components/capacity-warning";
import { SectionHeader } from "@/components/section-header";
import { SearchResultRow, TickerSearch } from "@/components/ticker-search";
import type { SearchHit } from "@/components/ticker-search";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { useDashboard } from "@/hooks/use-dashboard";
import { useTickerSearch } from "@/hooks/use-ticker-search";
import { MAX_STOCKS } from "@/screens/edit-screen";

function StockScreen() {
  const navigate = useNavigate();
  const params = useParams<{ symbol?: string }>();
  const editing = params.symbol !== undefined;
  const { doc, saveStocks } = useDashboard();
  // edit mode pre-fills the symbol in the input (EDITOR_UI §5: add and edit
  // are the same component, pre-populated) but does NOT pre-select it — the
  // saved stock greys out in the results list like the add flow, owner
  // feedback: no "focused current stock" highlight in edit mode.
  const [query, setQuery] = React.useState(params.symbol ?? "");
  const [selected, setSelected] = React.useState<SearchHit | null>(null);
  const { hits, loading } = useTickerSearch(query);

  if (!doc) {
    return (
      <AppScreen title="Stock" leading={<BackButton />}>
        <div />
      </AppScreen>
    );
  }

  const stocks = doc.stocks ?? [];
  const addedSymbols = new Set(stocks.map((s) => s.symbol));
  const atCapacity = stocks.length >= MAX_STOCKS && !editing;

  // selecting a hit does NOT re-order or hoist the results list: it just fills
  // the input with the ticker (and enables the footer button) — owner feedback.
  const onSelect = (hit: SearchHit) => {
    if (addedSymbols.has(hit.symbol)) return;
    setSelected(hit);
    setQuery(hit.symbol);
  };

  const save = () => {
    if (!selected) return;
    if (editing) {
      // replace the symbol in place — position (ord) is preserved (FR-12)
      saveStocks(stocks.map((s) => (s.symbol === params.symbol ? { symbol: selected.symbol } : s)));
    } else {
      saveStocks([...stocks, { symbol: selected.symbol }]);
    }
    void navigate("/");
  };

  return (
    <AppScreen
      title={editing ? "Edit Stock" : "Add Stock"}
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
          disabled={!selected}
          onClick={save}
        >
          {editing ? "Save Stock" : "Add Stock"}
        </Button>
      }
    >
      <TickerSearch
        query={query}
        onQueryChange={(next) => {
          setQuery(next);
          // typing past the chosen ticker invalidates the selection
          if (selected && next !== selected.symbol) setSelected(null);
        }}
      />

      {atCapacity ? (
        <div className="mt-3">
          <CapacityWarning kind="stocks" count={stocks.length} max={MAX_STOCKS} />
        </div>
      ) : null}

      {query ? (
        <>
          <SectionHeader label="Results" />
          {query && loading && hits.length === 0 ? (
            <div className="flex flex-col gap-2">
              <Skeleton className="h-12 rounded-lg" />
              <Skeleton className="h-12 rounded-lg" />
              <Skeleton className="h-12 rounded-lg" />
            </div>
          ) : null}
          {query && !loading && hits.length === 0 ? (
            <p className="px-1 py-2 text-body text-muted-foreground">No matches.</p>
          ) : null}
          <div className="flex flex-col gap-2">
            {hits.map((hit) => {
              const added = addedSymbols.has(hit.symbol);
              const isSelected = selected?.symbol === hit.symbol;
              return (
                <button
                  key={hit.symbol}
                  type="button"
                  disabled={added}
                  onClick={() => {
                    onSelect(hit);
                  }}
                  className={cn(
                    "rounded-lg bg-card px-4 py-3 text-left shadow-card press",
                    // mock `.sres.added`: chrome identical, content greys
                    // (SearchResultRow) — never fade the whole row.
                    isSelected && "ring-2 ring-accent",
                  )}
                >
                  <SearchResultRow hit={hit} added={added} selected={isSelected} />
                </button>
              );
            })}
          </div>
        </>
      ) : null}
    </AppScreen>
  );
}

export { StockScreen };
