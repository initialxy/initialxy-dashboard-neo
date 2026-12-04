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
    means NO DATA on the board (FR-7). `prev_close` is only meaningful for the
    1D period (baseline + change reference); it is never displayed.
    """

    symbol: str
    price: float
    prev_close: float | None
    history: tuple[float, ...]

    def change(self, period: ChartPeriod) -> float | None:
        """Card change value with per-period semantics (FR-1/FR-15).

        1D: vs previous close. 7D/30D: the period's change (last vs first
        point of the history) — these periods drop the prev-close baseline.
        """
        if not self.history:
            return None
        if period is ChartPeriod.D1:
            if self.prev_close is None:
                return None
            return self.price - self.prev_close
        first = self.history[0]
        return self.price - first

    def change_percent(self, period: ChartPeriod) -> float | None:
        """Signed percent change against the same baseline as `change()`.
        None ⇒ no data (FR-7) — callers render a placeholder, never a fake 0."""
        change = self.change(period)
        if change is None or not self.history:
            return None
        base = (
            self.prev_close
            if period is ChartPeriod.D1 and self.prev_close is not None
            else self.history[0]
        )
        if base == 0:
            return None
        return change / base * 100


class MarketProvider(Protocol):
    """What the market-data service needs from any provider."""

    def snapshot(self, symbols: Sequence[str], period: ChartPeriod) -> dict[str, StockSnapshot]:
        """Current data for `symbols` at `period`; missing keys ⇒ NO DATA."""
        ...

    def search(self, query: str) -> list[SearchHit]:
        """Ticker identity lookup (symbol, name, exchange) — no prices (FR-18)."""
        ...
