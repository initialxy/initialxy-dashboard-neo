"""Pydantic models — the dashboard document contract (NFR-7).

These models are the single source of truth for the Python↔TypeScript boundary:
FastAPI emits them as OpenAPI, and the editor generates TypeScript types from
that schema (ARCH §5.1). JSON uses camelCase; Python attributes are snake_case.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

_DUE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"

__all__ = [
    "DOC_VERSION",
    "BaseModel",
    "ChartPeriod",
    "ClockFormat",
    "DashboardDoc",
    "SearchHit",
    "Settings",
    "Stock",
    "StockQuote",
    "Task",
]


class _Camel(BaseModel):
    """Base with camelCase JSON and snake_case Python attributes."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
        frozen=True,
    )


DOC_VERSION = 1


class ClockFormat(StrEnum):
    H24 = "24h"
    H12 = "12h"


class ChartPeriod(StrEnum):
    D1 = "1D"
    D7 = "7D"
    D30 = "30D"


class Settings(_Camel):
    """Editor-editable settings (FR-16); the exhaustive phone surface."""

    clock_format: ClockFormat = ClockFormat.H24
    chart_period: ChartPeriod = ChartPeriod.D1


class Stock(_Camel):
    """A board stock slot; order is the list position (FR-12)."""

    symbol: str = Field(min_length=1)


class Task(_Camel):
    """A board task; no done state — finished tasks are removed (FR-4).

    `due` is an ISO date (`YYYY-MM-DD`) or None for "No date".
    """

    title: str = Field(min_length=1)
    due: str | None = Field(default=None, pattern=_DUE_PATTERN)


class DashboardDoc(_Camel):
    """The logical document `store.get_doc()` materializes (NFR-7)."""

    version: int = DOC_VERSION
    stocks: list[Stock] = Field(default_factory=list)
    tasks: list[Task] = Field(default_factory=list)
    settings: Settings = Field(default_factory=Settings)


class SearchHit(_Camel):
    """Ticker identity result for editor type-ahead (FR-18) — no price data."""

    symbol: str
    name: str
    exchange: str


class StockQuote(_Camel):
    """Editor view of one symbol's market data at the settings chart period
    (FR-15) — feeds the edit screen's price/sparkline/change chip (mock's
    stock rows). Null price/change and empty history mean NO DATA (FR-7).
    """

    symbol: str
    price: float | None = None
    change_percent: float | None = None
    history: list[float] = Field(default_factory=list)
