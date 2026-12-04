"""YFinanceProvider — Yahoo Finance via `yfinance` (ARCH §9 Q3).

The only module that imports yfinance besides tests. `yf.search` powers the
FR-18 identity lookup; quotes/history per FR-15. All network failure modes
bubble up as exceptions — the MarketService owns last-good fallback (FR-7).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import yfinance as yf

from server.market.provider import StockSnapshot
from server.models import ChartPeriod, SearchHit

__all__ = ["YFinanceProvider"]

_log = logging.getLogger(__name__)

# (yfinance period, yfinance interval) per chart period.
_PERIOD_ARGS: dict[ChartPeriod, tuple[str, str]] = {
    ChartPeriod.D1: ("1d", "5m"),
    ChartPeriod.D7: ("7d", "1h"),
    ChartPeriod.D30: ("1mo", "1d"),
}


class YFinanceProvider:
    def snapshot(self, symbols: Sequence[str], period: ChartPeriod) -> dict[str, StockSnapshot]:
        yf_period, yf_interval = _PERIOD_ARGS[period]
        out: dict[str, StockSnapshot] = {}
        for symbol in symbols:
            try:
                hist = yf.Ticker(symbol).history(period=yf_period, interval=yf_interval)
            except Exception:
                _log.warning("yfinance history failed for %s", symbol, exc_info=True)
                continue
            if hist.empty:
                continue
            closes: list[float] = [float(c) for c in hist["Close"].tolist() if c == c]
            if not closes:
                continue
            prev_close = closes[-2] if period is ChartPeriod.D1 and len(closes) >= 2 else None
            out[symbol] = StockSnapshot(
                symbol=symbol,
                price=closes[-1],
                prev_close=prev_close,
                history=tuple(closes),
            )
        return out

    def search(self, query: str) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []
        results: list[SearchHit] = []
        try:
            raw = yf.Search(q, max_results=12).quotes or []
        except Exception:
            _log.warning("yfinance search failed for %r", q, exc_info=True)
            return []
        for item in raw:
            symbol = item.get("symbol")
            if not isinstance(symbol, str) or not symbol:
                continue
            name = item.get("shortname") or item.get("longname") or symbol
            exchange = item.get("exchange") or item.get("full exchanges") or ""
            if not isinstance(name, str) or not isinstance(exchange, str):
                continue
            results.append(SearchHit(symbol=symbol, name=name, exchange=exchange))
        return results
