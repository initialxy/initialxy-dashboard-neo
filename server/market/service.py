"""MarketService — fetch discipline, freeze and caches (FR-17, FR-7, ARCH §6).

Owns everything volatile: last-good snapshots and the type-ahead cache live in
memory only, for the process lifetime. Nothing here touches the SD card.

Discipline:
- market open  → fetch at most once per `min_update_interval` (275 s);
- symbol-set/period change → refetch allowed after `min_refetch_interval` (30 s);
- market closed → frozen on the closing values (one cold-start fetch only);
- provider errors → keep last-good (cold start ⇒ empty ⇒ board shows NO DATA).
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from server.config import MarketConfig
from server.market.provider import MarketProvider, StockSnapshot
from server.models import ChartPeriod, SearchHit

__all__ = ["MarketService"]

_log = logging.getLogger(__name__)

_MIN_UPDATE_INTERVAL = timedelta(seconds=275)
_MIN_REFETCH_INTERVAL = timedelta(seconds=30)
_SEARCH_TTL = timedelta(hours=12)
_SEARCH_CAP = 100


class MarketService:
    def __init__(
        self,
        provider: MarketProvider,
        market: MarketConfig,
        clock: Callable[[], datetime],
        *,
        min_update_interval: timedelta = _MIN_UPDATE_INTERVAL,
        min_refetch_interval: timedelta = _MIN_REFETCH_INTERVAL,
    ) -> None:
        self._provider = provider
        self._market = market
        self._clock = clock
        self._min_update = min_update_interval
        self._min_refetch = min_refetch_interval

        self._last_fetch: datetime | None = None
        self._last_key: tuple[str, ...] | None = None
        self._last_good: dict[str, StockSnapshot] = {}
        self._search_cache: OrderedDict[str, tuple[datetime, list[SearchHit]]] = OrderedDict()

    # -- market session (FR-1/FR-17) ----------------------------------------

    def is_open(self, now: datetime | None = None) -> bool:
        """Session open? Weekdays in `market.timeZone`, open/close from config."""
        local = (now or self._clock()).astimezone(self._market.time_zone)
        if local.weekday() >= 5:
            return False
        hhmm = local.strftime("%H:%M")
        return self._market.open <= hhmm < self._market.close

    # -- snapshots -----------------------------------------------------------

    def _should_fetch(self, key: tuple[str, ...], now: datetime) -> bool:
        if self._last_fetch is None:
            return True
        if key != self._last_key:
            # Symbol set (or period) changed — refetch, but rate-limited.
            return now - self._last_fetch >= self._min_refetch
        if not self.is_open(now):
            # Closed ⇒ frozen on closing values; unfreeze only on cold start.
            return not self._last_good
        return now - self._last_fetch >= self._min_update

    def get_snapshot(self, symbols: Sequence[str], period: ChartPeriod) -> dict[str, StockSnapshot]:
        now = self._clock()
        key = (period.value, *symbols)
        if self._should_fetch(key, now):
            try:
                fetched = self._provider.snapshot(symbols, period)
            except Exception:
                _log.warning("market snapshot fetch failed", exc_info=True)
            else:
                self._last_fetch = now
                self._last_key = key
                self._last_good = fetched
        return dict(self._last_good)

    # -- type-ahead search (FR-18) -------------------------------------------

    def search(self, query: str) -> list[SearchHit]:
        now = self._clock()
        cached = self._search_cache.get(query)
        if cached is not None:
            fetched_at, hits = cached
            if now - fetched_at < _SEARCH_TTL:
                self._search_cache.move_to_end(query)
                return list(hits)
            del self._search_cache[query]
        try:
            hits = self._provider.search(query)
        except Exception:
            _log.warning("market search failed for %r", query, exc_info=True)
            return []
        self._search_cache[query] = (now, list(hits))
        while len(self._search_cache) > _SEARCH_CAP:
            self._search_cache.popitem(last=False)
        return list(hits)
