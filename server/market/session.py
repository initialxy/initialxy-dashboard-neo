"""MarketSession — the single owner of session math (FR-1/FR-17).

Two consumers used to compute session state independently with different
mechanisms: `MarketService` (minute arithmetic + post-close grace, for the
fetch discipline) and the board header (`board.py`, string comparison +
progress bar). One parse of the config's `"HH:MM"` strings, one weekday rule,
one time math — they can no longer drift.

- `is_open` — the true session state (strict; what the board shows);
- `polling` — open *or* inside the post-close grace that catches the
  official closing print (the fetch discipline's window; the original
  project's `close_ts + 300` leeway);
- `progress` — session progress 0-1, clamped (the header bar + the 1D
  chart's partial draw); 0.0 when closed;
- `until_close` — time remaining when open, else None (the header label).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from server.config import MarketConfig

__all__ = ["MarketSession", "SessionState"]

_CLOSE_GRACE_MINUTES = 5


def _minutes_of_day(hhmm: str) -> int:
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


@dataclass(frozen=True)
class SessionState:
    """Session state at one instant, computed in market-local time."""

    is_open: bool
    polling: bool
    progress: float
    until_close: timedelta | None


class MarketSession:
    """The session defined by a `MarketConfig`. Build once, query often."""

    def __init__(self, market: MarketConfig) -> None:
        self._market = market
        self._open_min = _minutes_of_day(market.open)
        self._close_min = _minutes_of_day(market.close)
        self._session_len = timedelta(minutes=self._close_min - self._open_min)

    def _at_minute(self, local: datetime, minute: int) -> datetime:
        return local.replace(hour=minute // 60, minute=minute % 60, second=0, microsecond=0)

    def state(self, now: datetime) -> SessionState:
        local = now.astimezone(self._market.time_zone)
        if local.weekday() >= 5:
            return SessionState(is_open=False, polling=False, progress=0.0, until_close=None)
        now_min = local.hour * 60 + local.minute
        local = local.replace(second=0, microsecond=0)  # minute-granular clock
        if self._open_min <= now_min < self._close_min:
            open_dt = self._at_minute(local, self._open_min)
            close_dt = self._at_minute(local, self._close_min)
            progress = min(max((local - open_dt) / self._session_len, 0.0), 1.0)
            return SessionState(True, True, progress, close_dt - local)
        # Closed: polling survives the close minute plus the grace window —
        # but never before the open (the old string-compare version had this
        # right; the first minute-arithmetic port did not — the test caught it).
        polling = self._open_min <= now_min <= self._close_min + _CLOSE_GRACE_MINUTES
        return SessionState(is_open=False, polling=polling, progress=0.0, until_close=None)
