"""MarketSession tests (Q1.2): the one session model — open/close boundaries,
weekends, post-close grace, progress and until-close. Both consumers (the
fetch discipline and the board header) share this, so it is tested directly."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from server.config import MarketConfig
from server.market.session import MarketSession

NY = ZoneInfo("America/New_York")


def _session() -> MarketSession:
    return MarketSession(MarketConfig(open="09:30", close="16:00", time_zone=NY))


def _ny(hour: int, minute: int, day: int = 4) -> datetime:
    # June 4 2025 is a Wednesday; June 7 is a Saturday.
    return datetime(2025, 6, day, hour, minute, tzinfo=NY)


def test_open_session_progress_and_until_close() -> None:
    state = _session().state(_ny(12, 45))  # exactly halfway through 09:30-16:00
    assert state.is_open
    assert state.polling
    assert state.progress == 0.5
    assert state.until_close == timedelta(hours=3, minutes=15)


def test_until_close_is_minute_granular_not_shrunk_by_seconds() -> None:
    # 12:45:59 must still read 3:15 until close — the label floors, so
    # subtracting seconds from a minute-truncated close was off by one.
    almost = _ny(12, 45).replace(second=59, microsecond=999999)
    state = _session().state(almost)
    assert state.until_close == timedelta(hours=3, minutes=15)
    assert state.progress == 0.5


def test_open_boundary_inclusive_close_exclusive_but_still_polling() -> None:
    assert _session().state(_ny(9, 30)).is_open
    late = _session().state(_ny(16, 0))  # the close minute: not open, grace polls
    assert not late.is_open
    assert late.polling
    assert late.progress == 0.0
    assert late.until_close is None


def test_before_open_is_closed_and_not_polling() -> None:
    state = _session().state(_ny(9, 29))
    assert not state.is_open
    assert not state.polling


def test_close_grace_window_expires_after_five_minutes() -> None:
    assert _session().state(_ny(16, 4)).polling  # inside the 5-minute grace
    assert not _session().state(_ny(16, 6)).polling  # grace over


def test_weekend_never_opens_and_never_polls() -> None:
    state = _session().state(_ny(12, 0, day=7))  # Saturday
    assert not state.is_open
    assert not state.polling
    assert state.progress == 0.0
    assert state.until_close is None


def test_accepts_any_aware_timezone() -> None:
    # 16:45 UTC == 12:45 New York (EDT) — the session converts internally.
    state = _session().state(datetime(2025, 6, 4, 16, 45, tzinfo=UTC))
    assert state.is_open
    assert state.progress == 0.5
