"""SQLite document store (A-5, ARCH §6).

Physical store only — the contract is the pydantic document (`server/models.py`).
WAL + synchronous=NORMAL, `PRAGMA user_version` migrations, one transaction per
list-replace (FR-13). Nothing volatile ever touches this file (NFR-2).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from server.models import DOC_VERSION, DashboardDoc, Settings, Stock, Task

__all__ = ["Store"]

_SCHEMA_VERSION = 1

_CREATE = """
CREATE TABLE stocks   (ord INTEGER PRIMARY KEY, symbol TEXT NOT NULL);
CREATE TABLE tasks    (ord INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Store:
    """Single-writer SQLite store for the dashboard document."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._migrate()

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        self._db.close()

    def _migrate(self) -> None:
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version == _SCHEMA_VERSION:
            return
        with self._db:  # one transaction for the whole migration
            if version == 0:
                self._db.executescript(_CREATE)
            self._db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    # -- reads -------------------------------------------------------------

    def get_doc(self) -> DashboardDoc:
        """Materialize the logical document (NFR-7)."""
        stocks = [
            Stock(symbol=row["symbol"])
            for row in self._db.execute("SELECT symbol FROM stocks ORDER BY ord")
        ]
        tasks = [
            Task(title=row["title"], due=row["due"])
            for row in self._db.execute("SELECT title, due FROM tasks ORDER BY ord")
        ]
        rows = self._db.execute("SELECT key, value FROM settings").fetchall()
        settings = Settings.model_validate({row["key"]: row["value"] for row in rows})
        return DashboardDoc(version=DOC_VERSION, stocks=stocks, tasks=tasks, settings=settings)

    # -- writes (one transaction each) --------------------------------------

    def put_stocks(self, stocks: list[Stock]) -> None:
        with self._db:
            self._db.execute("DELETE FROM stocks")
            self._db.executemany(
                "INSERT INTO stocks (ord, symbol) VALUES (?, ?)",
                [(i, s.symbol) for i, s in enumerate(stocks)],
            )

    def put_tasks(self, tasks: list[Task]) -> None:
        with self._db:
            self._db.execute("DELETE FROM tasks")
            self._db.executemany(
                "INSERT INTO tasks (ord, title, due) VALUES (?, ?, ?)",
                [(i, t.title, t.due) for i, t in enumerate(tasks)],
            )

    def put_settings(self, settings: Settings) -> None:
        with self._db:
            self._db.execute("DELETE FROM settings")
            self._db.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?)",
                [
                    ("clockFormat", settings.clock_format.value),
                    ("chartPeriod", settings.chart_period.value),
                ],
            )
