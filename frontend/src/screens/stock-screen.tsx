// Screen 3 · Add/Edit stock (TODO 6.5): one component, pre-populated in
// edit mode (mock's own note). TickerSearch → CapacityWarning → results.
// EDITOR_UI §5.
import * as React from "react";
import { useNavigate, useParams } from "react-router-dom";

import { AppScreen } from "@/components/app-screen";
import { BackButton } from "@/components/back-button";
import { CapacityWarning } from "@/components/capacity-warning";
import { SectionHeader } from "@/components/section-header";
import { TickerSearch } from "@/components/ticker-search";
import type { SearchHit } from "@/components/ticker-search";
import { Button } from "@/components/ui/button";
import { useDashboard } from "@/hooks/use-dashboard";
import { useTickerSearch } from "@/hooks/use-ticker-search";
import { MAX_STOCKS } from "@/screens/edit-screen";

function StockScreen() {
  const navigate = useNavigate();
  const params = useParams<{ symbol?: string }>();
  const editing = params.symbol !== undefined;
  const { doc, saveStocks } = useDashboard();
  const [query, setQuery] = React.useState("");
  const [selected, setSelected] = React.useState<SearchHit | null>(
    params.symbol ? { symbol: params.symbol, name: "", exchange: "" } : null,
  );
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

  const onSelect = (hit: SearchHit) => {
    if (addedSymbols.has(hit.symbol) && !editing) return;
    setSelected(hit);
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
          className="text-title font-semibold text-primary"
          onClick={() => {
            void navigate("/");
          }}
        >
          Cancel
        </button>
      }
      fixed={
        <div className="px-4">
          {atCapacity ? (
            <CapacityWarning kind="stocks" count={stocks.length} max={MAX_STOCKS} />
          ) : null}
        </div>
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
        onQueryChange={setQuery}
        hits={hits}
        loading={loading}
        addedSymbols={editing ? new Set() : addedSymbols}
        onSelect={onSelect}
      />
      {selected ? (
        <>
          <SectionHeader label="Selected" />
          <div className="mb-3 flex items-center gap-3 rounded-lg bg-accent p-4">
            <span className="w-16 text-title font-extrabold text-primary">{selected.symbol}</span>
            <span className="min-w-0 flex-1 truncate text-body text-secondary-foreground">
              {selected.name || "—"}
            </span>
          </div>
        </>
      ) : null}
    </AppScreen>
  );
}

export { StockScreen };
