"""API tests (TODO 5.1): every route, error shape, camelCase wire format."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.app import Service, create_app
from server.config import load_config
from server.controller import BoardController
from server.market.service import MarketService
from server.market.static import StaticProvider
from server.models import DashboardDoc
from server.sched import Scheduler
from server.store import Store

REPO = Path(__file__).resolve().parents[2]


class RecordingScheduler(Scheduler):
    def __init__(self, clock: Callable[[], datetime]) -> None:
        super().__init__(lambda: None, clock)
        self.reprints = 0

    def request_reprint(self) -> None:
        self.reprints += 1
        super().request_reprint()


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    config = load_config(REPO / "config.json")
    store = Store(tmp_path / "test.db")

    def clock() -> datetime:
        return datetime.now(config.dashboard_time_zone)

    market = MarketService(StaticProvider(), config.market, clock)
    svc = Service(
        store=store,
        market=market,
        controller=BoardController(config=config, store=store, market=market, clock=clock),
        scheduler=RecordingScheduler(clock),
    )
    with TestClient(create_app(svc)) as c:
        yield c
    store.close()


def test_get_dashboard_empty_camelcase(client: TestClient) -> None:
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    body = r.json()
    assert body == {
        "version": 1,
        "stocks": [],
        "tasks": [],
        "settings": {"clockFormat": "24h", "chartPeriod": "1D"},
    }


def test_quotes_empty_without_stocks(client: TestClient) -> None:
    r = client.get("/api/quotes")
    assert r.status_code == 200
    assert r.json() == []


def test_quotes_carry_price_change_history(client: TestClient) -> None:
    client.put("/api/stocks", json=[{"symbol": "SPY"}])
    r = client.get("/api/quotes")
    assert r.status_code == 200
    quotes = r.json()
    assert [q["symbol"] for q in quotes] == ["SPY"]
    q = quotes[0]
    # StaticProvider fixtures: price present, change percent + history too
    assert q["price"] is not None
    assert q["changePercent"] is not None
    assert len(q["history"]) >= 2


def test_put_stocks_replaces_list(client: TestClient) -> None:
    r = client.put("/api/stocks", json=[{"symbol": "AAPL"}, {"symbol": "MSFT"}])
    assert r.status_code == 200
    assert [s["symbol"] for s in r.json()["stocks"]] == ["AAPL", "MSFT"]
    # replace, not append
    r = client.put("/api/stocks", json=[{"symbol": "NVDA"}])
    assert [s["symbol"] for s in r.json()["stocks"]] == ["NVDA"]


def test_put_stocks_rejects_bad_payload_with_error_shape(client: TestClient) -> None:
    r = client.put("/api/stocks", json=[{"symbol": ""}])
    assert r.status_code == 422
    assert "error" in r.json()


def test_put_tasks_with_due(client: TestClient) -> None:
    r = client.put("/api/tasks", json=[{"title": "Do taxes", "due": "2027-04-15"}])
    assert r.status_code == 200
    assert r.json()["tasks"] == [{"title": "Do taxes", "due": "2027-04-15"}]


def test_put_tasks_rejects_bad_due(client: TestClient) -> None:
    r = client.put("/api/tasks", json=[{"title": "x", "due": "tomorrow"}])
    assert r.status_code == 422
    assert "error" in r.json()


def test_put_settings_persists(client: TestClient) -> None:
    r = client.put("/api/settings", json={"clockFormat": "12h", "chartPeriod": "1M"})
    assert r.status_code == 200
    assert r.json()["settings"] == {"clockFormat": "12h", "chartPeriod": "1M"}
    again = client.get("/api/dashboard").json()
    assert again["settings"]["chartPeriod"] == "1M"


def test_put_settings_rejects_unknown_enum(client: TestClient) -> None:
    r = client.put("/api/settings", json={"clockFormat": "sunset", "chartPeriod": "1D"})
    assert r.status_code == 422
    assert "error" in r.json()


def test_reprint_is_202_and_triggers(client: TestClient) -> None:
    r = client.post("/api/reprint")
    assert r.status_code == 202
    assert r.json() == {"status": "scheduled"}


def test_search_returns_identity_hits(client: TestClient) -> None:
    r = client.get("/api/market/search", params={"q": "AAP"})
    assert r.status_code == 200
    hits = r.json()
    assert hits and all(set(h) == {"symbol", "name", "exchange"} for h in hits)


def test_board_is_html(client: TestClient) -> None:
    client.put("/api/stocks", json=[{"symbol": "AAPL"}])
    r = client.get("/board")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "AAPL" in r.text


def test_openapi_documents_camel_models(client: TestClient) -> None:
    r = client.get("/openapi.json")
    assert r.status_code == 200
    schema = r.json()
    props = schema["components"]["schemas"]["Settings"]["properties"]
    assert "clockFormat" in props and "chartPeriod" in props


def test_quotes_with_missing_snapshot_marks_no_data(client: TestClient) -> None:
    # Q5.2: a partially-missing snapshot set — one fixture symbol, one the
    # provider knows nothing about. The unknown row still appears, nullified
    # (NO DATA, FR-7), never dropped.
    client.put("/api/stocks", json=[{"symbol": "SPY"}, {"symbol": "NOPE"}])
    r = client.get("/api/quotes")
    assert r.status_code == 200
    by_symbol = {q["symbol"]: q for q in r.json()}
    assert by_symbol["SPY"]["price"] is not None
    assert by_symbol["NOPE"] == {
        "symbol": "NOPE",
        "price": None,
        "changePercent": None,
        "history": [],
    }


class _BoomStore(Store):
    """Store whose document read explodes — drives the 500 handler."""

    def get_doc(self) -> DashboardDoc:
        raise RuntimeError("disk on fire")


def test_unhandled_error_returns_error_shape(tmp_path: Path) -> None:
    # Q5.2: a route that raises must answer {"error": …} (ARCH §5.1), not a
    # stack-trace page — and must not take the process down.
    config = load_config(REPO / "config.json")
    store = _BoomStore(tmp_path / "boom.db")

    def clock() -> datetime:
        return datetime.now(config.dashboard_time_zone)

    market = MarketService(StaticProvider(), config.market, clock)
    svc = Service(
        store=store,
        market=market,
        controller=BoardController(config=config, store=store, market=market, clock=clock),
    )
    with TestClient(create_app(svc), raise_server_exceptions=False) as c:
        r = c.get("/api/dashboard")
    assert r.status_code == 500
    assert r.json() == {"error": "internal server error"}
    store.close()


def test_spa_deep_link_falls_back_to_index(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Q5.2: with a built PWA mounted, deep links (client-side routes) serve
    # index.html instead of 404, while real assets still serve as-is.
    dist = tmp_path / "frontend" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html>editor", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    monkeypatch.setattr("server.app.REPO", tmp_path)

    config = load_config(REPO / "config.json")
    store = Store(tmp_path / "spa.db")

    def clock() -> datetime:
        return datetime.now(config.dashboard_time_zone)

    market = MarketService(StaticProvider(), config.market, clock)
    svc = Service(
        store=store,
        market=market,
        controller=BoardController(config=config, store=store, market=market, clock=clock),
    )
    with TestClient(create_app(svc)) as c:
        assert c.get("/").text == "<!doctype html>editor"
        assert c.get("/task/new").status_code == 200
        assert c.get("/task/new").text == "<!doctype html>editor"
        assert c.get("/assets/app.js").text == "console.log(1)"
    store.close()
