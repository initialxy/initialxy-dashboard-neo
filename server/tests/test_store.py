"""Store tests (TODO 1.2): atomicity, order preservation, settings round-trip."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from server.models import ChartPeriod, ClockFormat, Settings, Stock, Task
from server.store import Store


@pytest.fixture
def store(tmp_path: Path) -> Iterator[Store]:
    s = Store(tmp_path / "dashboard.db")
    yield s
    s.close()


def test_defaults_when_empty(store: Store) -> None:
    doc = store.get_doc()
    assert doc.stocks == []
    assert doc.tasks == []
    assert doc.settings.clock_format is ClockFormat.H24
    assert doc.settings.chart_period is ChartPeriod.D1


def test_stocks_round_trip_and_order(store: Store) -> None:
    store.put_stocks([Stock(symbol="AAPL"), Stock(symbol="MSFT"), Stock(symbol="NVDA")])
    # reorder: reverse
    store.put_stocks([Stock(symbol="NVDA"), Stock(symbol="MSFT"), Stock(symbol="AAPL")])
    doc = store.get_doc()
    assert [s.symbol for s in doc.stocks] == ["NVDA", "MSFT", "AAPL"]


def test_tasks_round_trip(store: Store) -> None:
    store.put_tasks(
        [
            Task(title="Ship it", due="2025-06-01"),
            Task(title="No date task", due=None),
        ]
    )
    doc = store.get_doc()
    assert [(t.title, t.due) for t in doc.tasks] == [
        ("Ship it", "2025-06-01"),
        ("No date task", None),
    ]


def test_settings_round_trip(store: Store) -> None:
    store.put_settings(Settings(clock_format=ClockFormat.H12, chart_period=ChartPeriod.D30))
    doc = store.get_doc()
    assert doc.settings.clock_format is ClockFormat.H12
    assert doc.settings.chart_period is ChartPeriod.D30


def test_atomicity_failed_replace_keeps_prior_state(store: Store) -> None:
    store.put_stocks([Stock(symbol="AAPL")])
    before = store.get_doc()

    # Simulate a failure mid-transaction: inject a bad row via raw SQL that
    # violates NOT NULL, then attempt the list-replace through a connection
    # whose insert fails partway.
    db = store._db
    try:
        with db:
            db.execute("DELETE FROM stocks")
            db.execute("INSERT INTO stocks (ord, symbol) VALUES (0, 'MSFT')")
            db.execute("INSERT INTO stocks (ord, symbol) VALUES (1, NULL)")  # NOT NULL violation
    except sqlite3.IntegrityError:
        pass
    else:  # pragma: no cover — the insert above must fail
        pytest.fail("expected IntegrityError")

    after = store.get_doc()
    # The failed transaction rolled back: prior state intact.
    assert [s.symbol for s in after.stocks] == [s.symbol for s in before.stocks]
    assert [s.symbol for s in after.stocks] == ["AAPL"]


def test_persistence_across_reopen(tmp_path: Path) -> None:
    path = tmp_path / "dashboard.db"
    s1 = Store(path)
    s1.put_stocks([Stock(symbol="AAPL")])
    s1.put_settings(Settings(chart_period=ChartPeriod.D7))
    s1.close()

    s2 = Store(path)
    doc = s2.get_doc()
    s2.close()
    assert [s.symbol for s in doc.stocks] == ["AAPL"]
    assert doc.settings.chart_period is ChartPeriod.D7
