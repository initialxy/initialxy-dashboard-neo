"""YFinanceProvider baseline math against canned Yahoo-shaped data (no network).

Guards the two real-world traps that produced wrong change % on the board:
1D must use `regularMarketPreviousClose` (not the adjusted `previousClose`,
and not the second-to-last intraday bar), and 5D/1M must baseline against the
close of the session immediately *before* the window opens (Yahoo's
`chartPreviousClose` semantics — SPY 1M on 2026-12-04 baselines on the
11-04 close, one day before the window's first bar).

The fake frame mimics only what the provider reads off a yfinance result
(`.empty`, `.index`, `["Close"].tolist()`) so no pandas stubs are needed.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from server.market.yfinance_provider import YFinanceProvider
from server.models import ChartPeriod


class _FakeSeries:
    def __init__(self, values: list[float]) -> None:
        self._values = values

    def tolist(self) -> list[float]:
        return self._values


class _FakeFrame:
    def __init__(self, index: list[datetime], closes: list[float]) -> None:
        self.index = index
        self.empty = not index
        self._series = {"Close": _FakeSeries(closes)}

    def __getitem__(self, key: str) -> _FakeSeries:
        assert key == "Close"
        return self._series[key]


def _frame(pairs: list[tuple[str, float]]) -> _FakeFrame:
    return _FakeFrame([datetime.fromisoformat(ts) for ts, _ in pairs], [c for _, c in pairs])


# Sessions around the SPY verification window: prev-of-window closes and the
# 5D / 1M window days. Oldest first, as yfinance returns.
_DAILY = _frame(
    [
        ("2026-11-04T00:00", 766.81),
        ("2026-11-27T00:00", 728.32),
        ("2026-11-30T00:00", 732.92),
        ("2026-12-01T00:00", 739.05),
        ("2026-12-02T00:00", 738.86),
        ("2026-12-03T00:00", 739.18),
        ("2026-12-04T00:00", 728.08),
    ]
)
# 1D intraday (5m bars of 2026-12-04); the second-to-last bar is deliberately
# NOT the prev close.
_INTRADAY = _frame(
    [
        ("2026-12-04T09:30", 735.74),
        ("2026-12-04T15:50", 730.02),
        ("2026-12-04T15:55", 728.16),
    ]
)
# 5D hourly window: Nov 30 → Dec 4.
_HOURLY = _frame(
    [
        ("2026-11-30T09:30", 730.54),
        ("2026-12-01T09:30", 733.10),
        ("2026-12-02T09:30", 739.20),
        ("2026-12-03T09:30", 738.90),
        ("2026-12-04T09:30", 739.10),
        ("2026-12-04T15:55", 728.16),
    ]
)
# 1M daily window: Nov 5 → Dec 4 (first bar Nov 5, so the baseline is Nov 4).
_MONTHLY = _frame(
    [
        ("2026-11-05T00:00", 733.00),
        ("2026-12-03T00:00", 739.18),
        ("2026-12-04T00:00", 728.08),
    ]
)


class _FakeTicker:
    def __init__(self, symbol: str) -> None:
        self.symbol = symbol

    def history(self, period: str = "", interval: str = "", **_: object) -> _FakeFrame:
        if interval == "5m":
            return _INTRADAY
        if interval == "1h":
            return _HOURLY
        if interval == "1d":
            return _DAILY if period == "3mo" else _MONTHLY
        raise AssertionError(f"unexpected history call: period={period} interval={interval}")

    @property
    def fast_info(self) -> dict[str, object]:
        return {
            "lastPrice": 728.08,
            # Raw quoted prev close (Yahoo website: 739.18) — the one we must use.
            "regularMarketPreviousClose": 739.18,
            # Dividend-adjusted; using this would give -1.33% on a -1.5% day.
            "previousClose": 737.88,
        }


@pytest.fixture
def fake_ticker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("server.market.yfinance_provider.yf.Ticker", _FakeTicker)


def test_quote_prev_close_uses_regular_market_not_adjusted(fake_ticker: None) -> None:
    assert YFinanceProvider._quote_prev_close("SPY") == pytest.approx(739.18)


def test_prev_session_close_is_session_before_window(fake_ticker: None) -> None:
    # 5D window opens 2026-11-30 ⇒ baseline is the 11-27 close (Yahoo chartPreviousClose).
    assert YFinanceProvider._prev_session_close("SPY", date(2026, 11, 30)) == pytest.approx(728.32)
    # 1M window opens 2026-11-05 ⇒ baseline is the 11-04 close.
    assert YFinanceProvider._prev_session_close("SPY", date(2026, 11, 5)) == pytest.approx(766.81)
    # Nothing before the window ⇒ no baseline ⇒ None (FR-7 placeholder, never fake 0).
    assert YFinanceProvider._prev_session_close("SPY", date(2026, 11, 4)) is None


def test_snapshot_baselines_per_period(fake_ticker: None) -> None:
    provider = YFinanceProvider()
    snap1 = provider.snapshot(["SPY"], ChartPeriod.D1)["SPY"]
    assert snap1.price == pytest.approx(728.16)
    assert snap1.prev_close == pytest.approx(739.18)  # NOT the 730.02 penultimate bar
    assert snap1.change_percent() == pytest.approx((728.16 - 739.18) / 739.18 * 100)

    snap5 = provider.snapshot(["SPY"], ChartPeriod.D5)["SPY"]
    assert snap5.prev_close == pytest.approx(728.32)

    snapm = provider.snapshot(["SPY"], ChartPeriod.M1)["SPY"]
    assert snapm.prev_close == pytest.approx(766.81)
