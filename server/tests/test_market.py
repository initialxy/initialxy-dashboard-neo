"""Market tests (TODO 2.1): fixture shapes per period, change math vs prev close."""

from __future__ import annotations

import pytest

from server.market.provider import StockSnapshot
from server.market.static import StaticProvider
from server.models import ChartPeriod


def test_static_snapshot_shapes() -> None:
    provider = StaticProvider()
    for period in ChartPeriod:
        snaps = provider.snapshot(["AAPL", "MSFT", "NOPE"], period)
        assert "NOPE" not in snaps  # unknown symbol ⇒ NO DATA (missing key)
        assert set(snaps) == {"AAPL", "MSFT"}
        for snap in snaps.values():
            assert snap.price > 0
            assert snap.history  # fixture always has history
            # prev_close is the change baseline for every period (FR-15).
            assert snap.prev_close is not None
    day = provider.snapshot(["AAPL"], ChartPeriod.D1)["AAPL"]
    assert len(day.history) == 78  # 5-minute intraday granularity (FR-15)


def test_change_math_all_periods_vs_prev_close() -> None:
    provider = StaticProvider()
    for period in ChartPeriod:
        snap = provider.snapshot(["AAPL"], period)["AAPL"]
        base = snap.prev_close
        assert base is not None
        assert snap.change() == pytest.approx(snap.price - base)
        pct = snap.change_percent()
        assert pct is not None
        assert pct == pytest.approx((snap.price - base) / base * 100)


def test_change_math_no_baseline_or_zero() -> None:
    no_base = StockSnapshot(symbol="X", price=10.0, prev_close=None, history=(10.0,))
    assert no_base.change() is None
    assert no_base.change_percent() is None
    zero_base = StockSnapshot(symbol="X", price=10.0, prev_close=0.0, history=(10.0,))
    assert zero_base.change_percent() is None


def test_static_search_identity_only() -> None:
    provider = StaticProvider()
    hits = provider.search("apple")
    assert hits
    assert all(h.symbol and h.name and h.exchange for h in hits)
    assert provider.search("zzzznope") == []
