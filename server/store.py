"""SQLite document store (A-5, ARCH §6).

Physical store only — the contract is the pydantic document (`server/models.py`).
WAL + synchronous=NORMAL, `PRAGMA user_version` migrations, one transaction per
list-replace (FR-13). Nothing volatile ever touches this file (NFR-2).

One connection, guarded by a lock: `check_same_thread=False` only silences
sqlite3's thread guard — concurrent cursors on a single connection from
threads (uvicorn's threadpool + the scheduler thread) corrupt each other's
results (rows arrive empty/short). Every method serializes on `_lock`.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Sequence
from enum import Enum
from pathlib import Path

from server.models import DOC_VERSION, DashboardDoc, Settings, Stock, Task

__all__ = ["Store"]

_SCHEMA_VERSION = 1

# IF NOT EXISTS keeps the migration idempotent: a DB that predates
# `PRAGMA user_version` tracking (tables present, version 0) reopens cleanly
# instead of crashing on "table already exists" (Q5.2).
_CREATE = """
CREATE TABLE IF NOT EXISTS stocks   (ord INTEGER PRIMARY KEY, symbol TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks    (ord INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Store:
    """Single-writer SQLite store for the dashboard document."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._migrate()

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _migrate(self) -> None:
        with self._lock:
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version == _SCHEMA_VERSION:
                return
            with self._db:  # one transaction for the whole migration
                if version == 0:
                    self._db.executescript(_CREATE)
                self._db.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    # -- reads -------------------------------------------------------------

    def get_doc(self) -> DashboardDoc:
        """Materialize the logical document (NFR-7).

        Rows are read **positionally**: `sqlite3.Row` answers integer keys
        exactly like a plain tuple, so this stays correct even if a connection
        ever hands back bare tuples (seen on-Pi: string keys on a tuple row
        blew up with IndexError). Column order is fixed by the SELECTs below.
        """
        with self._lock:
            stocks = [
                Stock(symbol=row[0])
                for row in self._db.execute("SELECT symbol FROM stocks ORDER BY ord")
            ]
            tasks = [
                Task(title=row[0], due=row[1])
                for row in self._db.execute("SELECT title, due FROM tasks ORDER BY ord")
            ]
            settings = Settings.model_validate(
                {row[0]: row[1] for row in self._db.execute("SELECT key, value FROM settings")}
            )
        return DashboardDoc(version=DOC_VERSION, stocks=stocks, tasks=tasks, settings=settings)

    # -- writes (one transaction each) --------------------------------------

    def _replace(
        self, delete_sql: str, insert_sql: str, rows: Sequence[tuple[object, ...]]
    ) -> None:
        """Replace a whole table in one transaction (FR-13), under the lock."""
        with self._lock, self._db:
            self._db.execute(delete_sql)
            self._db.executemany(insert_sql, rows)

    def put_stocks(self, stocks: list[Stock]) -> None:
        self._replace(
            "DELETE FROM stocks",
            "INSERT INTO stocks (ord, symbol) VALUES (?, ?)",
            [(i, s.symbol) for i, s in enumerate(stocks)],
        )

    def put_tasks(self, tasks: list[Task]) -> None:
        self._replace(
            "DELETE FROM tasks",
            "INSERT INTO tasks (ord, title, due) VALUES (?, ?, ?)",
            [(i, t.title, t.due) for i, t in enumerate(tasks)],
        )

    def put_settings(self, settings: Settings) -> None:
        """Persist every settings field, derived from the model — a new
        `Settings` field is stored automatically (the round-trip test in
        `test_store.py` fails loudly if a field can't be synthesized)."""
        rows = [
            (alias, value.value if isinstance(value, Enum) else value)
            for alias, value in settings.model_dump(by_alias=True).items()
        ]
        self._replace(
            "DELETE FROM settings",
            "INSERT INTO settings (key, value) VALUES (?, ?)",
            rows,
        )
