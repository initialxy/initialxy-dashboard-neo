"""BoardController — the single owner of the board data path (A-2/A-3/A-4 glue).

(doc → market snapshots → HTML) used to be implemented twice: the scheduler
pipeline (`main.Pipeline`) and the `/board` route each re-derived the chain,
and `/api/quotes` re-derived the snapshot step a third time. The controller
owns the chain once; the `/board` route, the `/api/quotes` route and the
scheduler pipeline all consume it.

The app-facing `Service` (`server/app.py`) references the controller, never
the renderer or the display — routes don't touch rendering or hardware, and
test/schema-dump fixtures don't have to fabricate them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from server.clock import Clock
from server.config import Config
from server.market.provider import StockSnapshot
from server.market.service import MarketService
from server.models import DashboardDoc, StockQuote
from server.render.board import board_html
from server.store import Store

__all__ = ["BoardController"]


@dataclass
class BoardController:
    config: Config
    store: Store
    market: MarketService
    clock: Clock

    def snapshots(self, doc: DashboardDoc) -> dict[str, StockSnapshot]:
        """Current snapshots for the doc's stocks at the settings chart period.

        The market service owns the fetch discipline (freeze, rate limits,
        last-good), so this is always cheap and never volatile-persisted.
        """
        symbols = [s.symbol for s in doc.stocks]
        return self.market.get_snapshot(symbols, doc.settings.chart_period)

    def board_html(self, now: datetime | None = None) -> str:
        """The zero-JS board page body (FR-1). `now` defaults to the clock."""
        doc = self.store.get_doc()
        return board_html(doc, self.snapshots(doc), now or self.clock(), self.config)

    def quotes(self) -> list[StockQuote]:
        """Editor stock rows: price + change + sparkline history per symbol.

        Symbols without a snapshot (cold start, provider down) still appear
        with null price/change and empty history ⇒ NO DATA (FR-7).
        """
        doc = self.store.get_doc()
        snapshots = self.snapshots(doc)
        quotes: list[StockQuote] = []
        for stock in doc.stocks:
            snap = snapshots.get(stock.symbol)
            quotes.append(
                StockQuote(
                    symbol=stock.symbol,
                    price=snap.price if snap is not None else None,
                    change_percent=snap.change_percent() if snap is not None else None,
                    history=list(snap.history) if snap is not None else [],
                )
            )
        return quotes
