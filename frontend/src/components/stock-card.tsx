import type * as React from "react";

import { cn } from "@/lib/utils";
import { ChangeChip } from "@/components/change-chip";
import { RowShell } from "@/components/row-shell";
import { Sparkline } from "@/components/sparkline";

/**
 * Stock card: symbol + price/sparkline/change (fed from GET /api/quotes at
 * the settings chart period — mock screen 1); the quote visuals hide until
 * data arrives (FR-7: cold start renders NO DATA, never a fake 0).
 * `muted` = beyond board capacity: chrome identical, content greys
 * (EDITOR_UI §3 `.card.off`). EDITOR_UI §4.5.
 */
interface StockCardProps {
  symbol: string;
  price?: number | undefined;
  history?: number[] | undefined;
  changePercent?: number | undefined;
  muted?: boolean | undefined;
  grip?: React.ComponentProps<"span"> | undefined;
  onDelete: () => void;
  onOpen: () => void;
}

function StockCard({
  symbol,
  price,
  history,
  changePercent,
  muted,
  grip,
  onDelete,
  onOpen,
}: StockCardProps) {
  return (
    <RowShell grip={grip} muted={muted} onDelete={onDelete} onOpen={onOpen} className="mb-3">
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className={cn("text-symbol font-extrabold", muted && "text-muted-foreground")}>
            {symbol}
          </span>
          {price !== undefined ? (
            <span className="font-mono text-symbol text-secondary-foreground">
              {price.toFixed(2)}
            </span>
          ) : null}
        </div>
        {history && history.length >= 2 ? (
          <div className="mt-2">
            <Sparkline
              values={history}
              stroke={
                muted
                  ? "var(--color-muted-foreground)"
                  : changePercent !== undefined && changePercent < 0
                    ? "var(--color-destructive)"
                    : "var(--color-success)"
              }
            />
          </div>
        ) : null}
      </div>
      {changePercent !== undefined ? (
        <ChangeChip
          percent={changePercent}
          className={cn(muted && "bg-muted text-muted-foreground")}
        />
      ) : null}
    </RowShell>
  );
}

export { StockCard };
