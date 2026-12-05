"""MarketProvider protocol + snapshot shape (A-3, FR-15/FR-18).

The protocol is the swap seam: `YFinanceProvider` and `StaticProvider` both
implement it, and nothing outside `server/market/` knows which is which.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from server.models import ChartPeriod, SearchHit

__all__ = ["MarketProvider", "StockSnapshot"]


@dataclass(frozen=True)
class StockSnapshot:
    """One symbol's data for the current chart period (FR-15).

    `history` is the period's price series (oldest → newest). Empty history
    means NO DATA on the board (FR-7). `prev_close` is the change baseline for
    **every** period — Yahoo's `chartPreviousClose` semantics: for 1D the
    previous session's close, for 5D/1M the close of the session immediately
    before the period window opens. It is never displayed.
    """

    symbol: str
    price: float
    prev_close: float | None
    history: tuple[float, ...]

    def change(self) -> float | None:
        """Card change value: price vs `prev_close` (FR-1/FR-15), all periods."""
        if self.prev_close is None:
            return None
        return self.price - self.prev_close

    def change_percent(self) -> float | None:
        """Signed percent change vs `prev_close` (all periods).
        None ⇒ no data (FR-7) — callers render a placeholder, never a fake 0."""
        change = self.change()
        if change is None or self.prev_close is None or self.prev_close == 0:
            return None
        return change / self.prev_close * 100


class MarketProvider(Protocol):
    """What the market-data service needs from any provider."""

    def snapshot(self, symbols: Sequence[str], period: ChartPeriod) -> dict[str, StockSnapshot]:
        """Current data for `symbols` at `period`; missing keys ⇒ NO DATA."""
        ...

    def search(self, query: str) -> list[SearchHit]:
        """Ticker identity lookup (symbol, name, exchange) — no prices (FR-18)."""
        ...
