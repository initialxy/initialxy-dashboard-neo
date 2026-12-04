import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { Skeleton } from "@/components/ui/skeleton";
import type { components } from "@/api/schema";

type SearchHit = components["schemas"]["SearchHit"];

/** One type-ahead result row: fixed 64 px ticker column so names line up.
 *  EDITOR_UI §4.9 (`.sres`); `added` = already on the list, greyed + non-selectable. */
function SearchResultRow({ hit, added }: { hit: SearchHit; added: boolean }) {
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
    </span>
  );
}

/** Ticker type-ahead (EDITOR_UI §4.9). Results are server-driven
 *  (`shouldFilter={false}` — the server caches, cmdk must not re-filter). */
interface TickerSearchProps {
  query: string;
  onQueryChange: (query: string) => void;
  hits: SearchHit[];
  loading: boolean;
  /** Symbols already on the board (greyed, non-selectable). */
  addedSymbols: ReadonlySet<string>;
  onSelect: (hit: SearchHit) => void;
}

function TickerSearch({
  query,
  onQueryChange,
  hits,
  loading,
  addedSymbols,
  onSelect,
}: TickerSearchProps) {
  return (
    <Command shouldFilter={false} className="rounded-lg bg-card text-foreground shadow-card">
      <CommandInput
        placeholder="Ticker or company"
        value={query}
        onValueChange={onQueryChange}
        className="h-12 text-lead font-semibold"
      />
      {query ? (
        <button
          type="button"
          aria-label="Clear"
          onClick={() => {
            onQueryChange("");
          }}
          className="absolute top-3.5 right-7 flex size-4 items-center justify-center rounded-full bg-muted text-caption font-bold text-secondary-foreground"
        >
          <X className="size-3" aria-hidden />
        </button>
      ) : null}
      <CommandList className="max-h-none">
        {query && loading && hits.length === 0 ? (
          <div className="flex flex-col gap-2 p-4">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-8 w-full" />
          </div>
        ) : null}
        {query && !loading && hits.length === 0 ? <CommandEmpty>No matches.</CommandEmpty> : null}
        <CommandGroup>
          {hits.map((hit) => {
            const added = addedSymbols.has(hit.symbol);
            return (
              <CommandItem
                key={hit.symbol}
                value={hit.symbol}
                disabled={added}
                onSelect={() => {
                  onSelect(hit);
                }}
                className="my-1 rounded-lg px-4 py-3 data-[disabled=true]:opacity-100 data-[selected=true]:bg-accent"
              >
                <SearchResultRow hit={hit} added={added} />
              </CommandItem>
            );
          })}
        </CommandGroup>
      </CommandList>
    </Command>
  );
}

export { SearchResultRow, TickerSearch };
export type { SearchHit };
