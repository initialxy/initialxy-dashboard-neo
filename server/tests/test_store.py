"""Store tests (TODO 1.2): atomicity, order preservation, settings round-trip."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from enum import Enum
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
    store.put_settings(Settings(clock_format=ClockFormat.H12, chart_period=ChartPeriod.M1))
    doc = store.get_doc()
    assert doc.settings.clock_format is ClockFormat.H12
    assert doc.settings.chart_period is ChartPeriod.M1


def _synthetic(name: str, annotation: object, default: object) -> object:
    """A non-default value for one `Settings` field.

    Unknown types raise loudly: a new `Settings` field must be covered here,
    never silently dropped by the store.
    """
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        for member in annotation:
            if member != default:
                return member
        raise AssertionError(f"Enum {annotation!r} has a single member — no alternate for {name}")
    if annotation is bool:
        return not default
    if annotation is str:
        return f"synthetic-{name}"
    if annotation is int:
        return (default if isinstance(default, int) else 0) + 1
    raise AssertionError(
        f"No synthetic value for Settings.{name}: {annotation!r} — extend "
        "_synthetic so the new field stays covered by the round-trip test."
    )


def test_put_settings_round_trips_every_field(store: Store) -> None:
    # Q1.4 guard: every Settings field survives put_settings → get_doc. If a
    # field is added without store coverage this fails loudly.
    for name, field in Settings.model_fields.items():
        value = _synthetic(name, field.annotation, field.default)
        settings = Settings.model_validate({name: value})
        store.put_settings(settings)
        loaded = store.get_doc().settings
        assert loaded.model_dump() == settings.model_dump(), f"field {name!r} did not round-trip"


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


def test_get_doc_survives_tuple_rows(store: Store) -> None:
    # Regression (on-Pi IndexError): a connection that hands back bare tuples
    # instead of sqlite3.Row must not break get_doc — rows are read
    # positionally.
    store.put_stocks([Stock(symbol="SPY")])
    store.put_tasks([Task(title="t", due=None)])
    store.put_settings(Settings())
    store._db.row_factory = None  # force plain-tuple rows
    doc = store.get_doc()
    assert [s.symbol for s in doc.stocks] == ["SPY"]
    assert [(t.title, t.due) for t in doc.tasks] == [("t", None)]


def test_concurrent_threads_do_not_corrupt_rows(store: Store) -> None:
    # Regression (on-Pi IndexError): uvicorn's threadpool and the scheduler
    # thread share one connection; concurrent cursors used to corrupt results
    # (empty/short rows). The store lock must serialize them.
    store.put_stocks([Stock(symbol="SPY")])
    store.put_tasks([Task(title="t", due=None)])
    errors: list[str] = []

    def work() -> None:
        for _ in range(150):
            try:
                doc = store.get_doc()
                assert [s.symbol for s in doc.stocks] == ["SPY"]
                assert [(t.title, t.due) for t in doc.tasks] == [("t", None)]
            except Exception as exc:
                errors.append(repr(exc))

    threads = [threading.Thread(target=work) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors


def test_persistence_across_reopen(tmp_path: Path) -> None:
    path = tmp_path / "dashboard.db"
    s1 = Store(path)
    s1.put_stocks([Stock(symbol="AAPL")])
    s1.put_settings(Settings(chart_period=ChartPeriod.D5))
    s1.close()

    s2 = Store(path)
    doc = s2.get_doc()
    s2.close()
    assert [s.symbol for s in doc.stocks] == ["AAPL"]
    assert doc.settings.chart_period is ChartPeriod.D5


def test_migration_creates_and_stamps_fresh_db(tmp_path: Path) -> None:
    # Q5.2: the v0 branch — a brand-new DB (user_version 0, no tables) gets
    # the schema and the version stamp in one migration transaction.
    path = tmp_path / "fresh.db"
    store = Store(path)
    store.put_stocks([Stock(symbol="SPY")])
    assert [s.symbol for s in store.get_doc().stocks] == ["SPY"]
    store.close()

    with sqlite3.connect(path) as con:
        version = con.execute("PRAGMA user_version").fetchone()[0]
    assert version == 1


def test_migration_reopens_legacy_db_without_stamp(tmp_path: Path) -> None:
    # Q5.2: a DB that predates user_version tracking — tables present, stamp
    # 0. The migration must be idempotent (CREATE TABLE IF NOT EXISTS) and
    # land the DB on the current schema without losing rows.
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as con:
        con.executescript(
            """
            CREATE TABLE stocks   (ord INTEGER PRIMARY KEY, symbol TEXT NOT NULL);
            CREATE TABLE tasks    (ord INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT);
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """
        )
        con.execute("INSERT INTO stocks (ord, symbol) VALUES (0, 'MSFT')")
        con.execute("INSERT INTO settings (key, value) VALUES ('clockFormat', '12h')")
        assert con.execute("PRAGMA user_version").fetchone()[0] == 0

    store = Store(path)
    doc = store.get_doc()
    store.close()
    assert [s.symbol for s in doc.stocks] == ["MSFT"]
    assert doc.settings.clock_format is ClockFormat.H12
