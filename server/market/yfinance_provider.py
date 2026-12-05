"""YFinanceProvider — Yahoo Finance via `yfinance` (ARCH §9 Q3).

The only module that imports yfinance besides tests. `yf.search` powers the
FR-18 identity lookup; quotes/history per FR-15. All network failure modes
bubble up as exceptions — the MarketService owns last-good fallback (FR-7).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import date

import yfinance as yf

from server.market.provider import StockSnapshot
from server.models import ChartPeriod, SearchHit

__all__ = ["YFinanceProvider"]

_log = logging.getLogger(__name__)

# (yfinance period, yfinance interval) per chart period.
_PERIOD_ARGS: dict[ChartPeriod, tuple[str, str]] = {
    ChartPeriod.D1: ("1d", "5m"),
    ChartPeriod.D5: ("5d", "1h"),
    ChartPeriod.M1: ("1mo", "1d"),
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
            window_start = hist.index[0].date()
            prev_close = (
                self._quote_prev_close(symbol)
                if period is ChartPeriod.D1
                else self._prev_session_close(symbol, window_start)
            )
            out[symbol] = StockSnapshot(
                symbol=symbol,
                price=closes[-1],
                prev_close=prev_close,
                history=tuple(closes),
            )
        return out

    @staticmethod
    def _quote_prev_close(symbol: str) -> float | None:
        """Previous session's close (1D baseline).

        Must come from `fast_info["regularMarketPreviousClose"]` — the second-to-last
        5m bar of today is NOT yesterday's close (that made the 1D change % show
        the intra-bar wobble, e.g. -0.03% on a -1.5% day). `fast_info["previousClose"]`
        is dividend-adjusted and does not match the quoted change, so use the
        raw regularMarketPreviousClose, same as the original dashboard did.
        """
        try:
            raw = yf.Ticker(symbol).fast_info["regularMarketPreviousClose"]
        except Exception:
            _log.warning("yfinance fast_info failed for %s", symbol, exc_info=True)
            return None
        if raw is None or raw != raw:
            return None
        return float(raw)

    @staticmethod
    def _prev_session_close(symbol: str, window_start: date) -> float | None:
        """Close of the last session strictly before `window_start` (5D/1M baseline).

        Yahoo's 5D/1M change % is measured against its `chartPreviousClose` — the
        close of the session immediately before the chart window opens, not the
        first point of the window (e.g. SPY 1M on 2026-12-04 baselines against
        the 11-04 close, one day before the window's first bar).
        """
        try:
            daily = yf.Ticker(symbol).history(period="3mo", interval="1d")
        except Exception:
            _log.warning("yfinance daily history failed for %s", symbol, exc_info=True)
            return None
        prior: float | None = None
        for ts, close in zip(daily.index, daily["Close"].tolist(), strict=True):
            val = float(close)
            if val != val:  # NaN
                continue
            if ts.date() >= window_start:
                break
            prior = val
        return prior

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
