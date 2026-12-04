"""StaticProvider — committed fixtures for dev, CI and `--no-display` (ARCH §9 Q3).

Serves `server/market/fixtures/quotes.json`; everything else about the system
is testable without network. Unknown symbols simply get no snapshot ⇒ NO DATA.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from server.market.provider import StockSnapshot
from server.models import ChartPeriod, SearchHit

__all__ = ["StaticProvider"]

_FIXTURES = Path(__file__).parent / "fixtures"


class _QuoteFixture(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    price: float
    prev_close: float | None = Field(default=None, alias="prevClose")
    history: dict[str, list[float]]


class _SearchFixture(BaseModel):
    symbol: str
    name: str
    exchange: str


class StaticProvider:
    def __init__(self, quotes_path: Path = _FIXTURES / "quotes.json") -> None:
        raw = json.loads(quotes_path.read_text(encoding="utf-8"))
        self._quotes: dict[str, _QuoteFixture] = {
            key: _QuoteFixture.model_validate(value) for key, value in raw.items()
        }
        directory = _FIXTURES / "directory.json"
        raw_dir = json.loads(directory.read_text(encoding="utf-8"))
        self._directory: dict[str, _SearchFixture] = {
            key: _SearchFixture.model_validate(value) for key, value in raw_dir.items()
        }

    def snapshot(self, symbols: Sequence[str], period: ChartPeriod) -> dict[str, StockSnapshot]:
        out: dict[str, StockSnapshot] = {}
        for symbol in symbols:
            entry = self._quotes.get(symbol)
            if entry is None:
                continue
            history = entry.history.get(period.value, [])
            out[symbol] = StockSnapshot(
                symbol=symbol,
                price=entry.price,
                prev_close=entry.prev_close if period is ChartPeriod.D1 else None,
                history=tuple(history),
            )
        return out

    def search(self, query: str) -> list[SearchHit]:
        q = query.strip().upper()
        return [
            SearchHit(symbol=h.symbol, name=h.name, exchange=h.exchange)
            for h in self._directory.values()
            if q in h.symbol.upper() or q in h.name.upper()
        ]
