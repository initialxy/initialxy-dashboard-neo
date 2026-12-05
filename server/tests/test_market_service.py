"""MarketService tests (TODO 2.2/2.3): freeze & refetch gates, last-good
fallback, search TTL + cap — all with a fake clock and a scripted provider."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from server.config import MarketConfig
from server.market.provider import StockSnapshot
from server.market.service import MarketService
from server.market.session import MarketSession
from server.models import ChartPeriod, SearchHit

NY = ZoneInfo("America/New_York")


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


class FakeProvider:
    def __init__(self) -> None:
        self.snapshot_calls = 0
        self.search_calls = 0
        self.fail = False

    def snapshot(self, symbols: Sequence[str], period: ChartPeriod) -> dict[str, StockSnapshot]:
        self.snapshot_calls += 1
        if self.fail:
            raise RuntimeError("network down")
        return {s: StockSnapshot(s, 100.0 + self.snapshot_calls, None, (1.0, 2.0)) for s in symbols}

    def search(self, query: str) -> list[SearchHit]:
        self.search_calls += 1
        if self.fail:
            raise RuntimeError("network down")
        return [SearchHit(symbol=query.upper(), name=f"{query} co", exchange="NMS")]


def _market() -> MarketConfig:
    return MarketConfig(open="09:30", close="16:00", time_zone=NY)


def _during_session() -> FakeClock:
    # A Wednesday 10:00 New York.
    return FakeClock(datetime(2025, 6, 4, 10, 0, tzinfo=NY))


def test_open_session_fetches_and_freezes_gate() -> None:
    clock = _during_session()
    provider = FakeProvider()
    svc = MarketService(provider, _market(), clock)

    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1

    # 4 minutes later, still open: under the 275 s gate ⇒ no fetch.
    clock.advance(seconds=240)
    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1

    # Past 275 s since last fetch ⇒ fetch again.
    clock.advance(seconds=40)
    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 2


def test_closed_market_frozen_on_closing_values() -> None:
    clock = FakeClock(datetime(2025, 6, 4, 17, 0, tzinfo=NY))  # Wednesday after close
    provider = FakeProvider()
    svc = MarketService(provider, _market(), clock)

    first = svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1  # cold start needs one fetch
    assert first["AAPL"].price == 101.0

    clock.advance(hours=5)  # still closed
    again = svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1  # frozen
    assert again["AAPL"].price == 101.0

    # Weekend also frozen.
    clock.now = datetime(2025, 6, 7, 12, 0, tzinfo=NY)  # Saturday
    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1
    assert not MarketSession(_market()).state(clock.now).is_open


def test_post_close_grace_catches_closing_print() -> None:
    # Last poll 15:56; the 275 s gate expires inside the 5-minute grace,
    # so one more poll catches the official closing print. Past the grace
    # the day is frozen (the original project's `close_ts + 300` leeway).
    clock = FakeClock(datetime(2025, 6, 4, 15, 56, tzinfo=NY))
    provider = FakeProvider()
    svc = MarketService(provider, _market(), clock)
    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1

    clock.advance(minutes=5)  # 16:01 — inside grace, past the 275 s gate
    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 2

    clock.advance(minutes=10)  # 16:11 — grace over: frozen for the night
    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 2
    assert not MarketSession(_market()).state(clock.now).is_open


def test_symbol_set_change_refetch_gate() -> None:
    clock = _during_session()
    provider = FakeProvider()
    svc = MarketService(provider, _market(), clock)

    svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1

    # Symbol set changes immediately: within the 30 s refetch gate ⇒ blocked.
    clock.advance(seconds=10)
    svc.get_snapshot(["AAPL", "MSFT"], ChartPeriod.D1)
    assert provider.snapshot_calls == 1

    # Past 30 s ⇒ refetch with the new set.
    clock.advance(seconds=25)
    snaps = svc.get_snapshot(["AAPL", "MSFT"], ChartPeriod.D1)
    assert provider.snapshot_calls == 2
    assert set(snaps) == {"AAPL", "MSFT"}


def test_provider_error_keeps_last_good() -> None:
    clock = _during_session()
    provider = FakeProvider()
    svc = MarketService(provider, _market(), clock)

    good = svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert good["AAPL"].price == 101.0

    provider.fail = True
    clock.advance(seconds=300)
    degraded = svc.get_snapshot(["AAPL"], ChartPeriod.D1)
    assert degraded["AAPL"].price == 101.0  # last-good survives (FR-7)


def test_cold_start_with_no_data() -> None:
    clock = _during_session()
    provider = FakeProvider()
    provider.fail = True
    svc = MarketService(provider, _market(), clock)
    assert svc.get_snapshot(["AAPL"], ChartPeriod.D1) == {}  # ⇒ NO DATA (FR-7)


def test_search_cache_ttl_and_cap() -> None:
    clock = _during_session()
    provider = FakeProvider()
    svc = MarketService(provider, _market(), clock)

    svc.search("aapl")
    svc.search("aapl")  # cache hit
    assert provider.search_calls == 1

    clock.advance(hours=13)  # past the 12 h TTL
    svc.search("aapl")
    assert provider.search_calls == 2

    # Cap: 100 distinct queries evict oldest.
    clock = _during_session()
    provider2 = FakeProvider()
    svc2 = MarketService(provider2, _market(), clock)
    for i in range(101):
        svc2.search(f"q{i}")
    # First entry evicted ⇒ re-querying it hits the provider again.
    svc2.search("q0")
    assert provider2.search_calls == 102


def test_search_error_returns_empty_and_is_not_cached() -> None:
    clock = _during_session()
    provider = FakeProvider()
    provider.fail = True
    svc = MarketService(provider, _market(), clock)
    assert svc.search("aapl") == []

    provider.fail = False
    hits = svc.search("aapl")  # failure was not cached — retry succeeds
    assert [h.symbol for h in hits] == ["AAPL"]
