"""Market tests (TODO 2.1): fixture shapes per period, change math both semantics."""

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
            if period is ChartPeriod.D1:
                assert snap.prev_close is not None
            else:
                assert snap.prev_close is None  # 7D/30D drop the prev-close baseline
    day = provider.snapshot(["AAPL"], ChartPeriod.D1)["AAPL"]
    assert len(day.history) == 78  # 5-minute intraday granularity (FR-15)


def test_change_math_1d_vs_period() -> None:
    provider = StaticProvider()
    d1 = provider.snapshot(["AAPL"], ChartPeriod.D1)["AAPL"]
    assert d1.change(ChartPeriod.D1) == pytest.approx(d1.price - (d1.prev_close or 0.0))

    d30 = provider.snapshot(["AAPL"], ChartPeriod.D30)["AAPL"]
    assert d30.change(ChartPeriod.D30) == pytest.approx(d30.price - d30.history[0])
    # …and the same snapshot under 1D semantics would use prev close if present:
    assert d30.change(ChartPeriod.D1) is None  # 7D/30D snapshots carry no prev close


def test_change_math_empty_history() -> None:
    snap = StockSnapshot(symbol="X", price=0.0, prev_close=None, history=())
    assert snap.change(ChartPeriod.D1) is None
    assert snap.change(ChartPeriod.D7) is None


def test_static_search_identity_only() -> None:
    provider = StaticProvider()
    hits = provider.search("apple")
    assert hits
    assert all(h.symbol and h.name and h.exchange for h in hits)
    assert provider.search("zzzznope") == []
