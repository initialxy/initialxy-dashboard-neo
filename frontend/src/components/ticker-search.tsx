// Ticker search — the mock's `.searchbar` card + external `.sres` result list
// (EDITOR_UI §4.9, screen 3): the bar is a search card; results render as
// separate list rows under a "RESULTS" header, so the composer never swallows
// the screen. Kept plain elements instead of cmdk's dropdown layout to match
// the mock exactly.
import { Search, X } from "lucide-react";

import { useDeferredFocus } from "@/hooks/use-deferred-focus";
import { cn } from "@/lib/utils";
import type { components } from "@/api/schema";

type SearchHit = components["schemas"]["SearchHit"];

/** One type-ahead result row: fixed 64 px ticker column so names line up.
 *  EDITOR_UI §4.9 (`.sres`); `added` = already on the list, greyed +
 *  non-selectable; `selected` = the row the footer button will add. */
function SearchResultRow({
  hit,
  added,
  selected,
}: {
  hit: SearchHit;
  added: boolean;
  selected: boolean;
}) {
  return (
    <span className="flex w-full items-center gap-3">
      <span
        className={cn("w-16 shrink-0 text-title font-extrabold", added && "text-muted-foreground")}
      >
        {hit.symbol}
      </span>
      <span
        className={cn(
          "min-w-0 flex-1 truncate text-body font-medium text-secondary-foreground",
          added && "text-muted-foreground",
        )}
      >
        {hit.name}
      </span>
      <span className="font-mono text-micro font-semibold tracking-wide text-muted-foreground">
        {hit.exchange}
      </span>
      <span
        aria-hidden
        className={cn(
          "size-2 shrink-0 rounded-full",
          selected && !added ? "bg-accent" : "bg-transparent",
        )}
      />
    </span>
  );
}

/** Search bar card (`.searchbar`): icon + input + clear affordance. */
interface TickerSearchProps {
  query: string;
  onQueryChange: (query: string) => void;
  className?: string;
}

function TickerSearch({ query, onQueryChange, className }: TickerSearchProps) {
  // focus lands after the screen-push transition, so the soft keyboard never
  // fights the slide-in (same rule as the task composer)
  const inputRef = useDeferredFocus<HTMLInputElement>();
  return (
    <div
      className={cn(
        // mock `.searchbar`: 12/16 padding around the 16 px query text.
        // `press` lives on the card, not the inner input: the card IS the
        // field's visual body (bg/shadow/focus ring), so the whole outline
        // bounces like the Textarea does. The clear button drops its own
        // press — the card's :active covers child taps (no double bounce).
        "press flex items-center gap-3 rounded-lg bg-card px-4 py-3 shadow-card focus-within:ring-2 focus-within:ring-primary",
        className,
      )}
    >
      <Search className="size-4 shrink-0 text-muted-foreground" aria-hidden />
      <input
        type="text"
        value={query}
        onChange={(event) => {
          onQueryChange(event.target.value);
        }}
        placeholder="Ticker or company"
        aria-label="Ticker or company"
        ref={inputRef}
        className="w-full min-w-0 bg-transparent text-lead font-semibold outline-none placeholder:text-muted-foreground"
      />
      {query ? (
        <button
          type="button"
          aria-label="Clear"
          onClick={() => {
            onQueryChange("");
          }}
          className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-secondary-foreground"
        >
          <X className="size-3" aria-hidden />
        </button>
      ) : null}
    </div>
  );
}

export { SearchResultRow, TickerSearch };
export type { SearchHit };
