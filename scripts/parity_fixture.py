"""Mockup-parity fixture data (design-time tooling, TODO 3.6).

Re-expresses the exact content of `ui_design/dashboard.html` through the
production pipeline (store doc → snapshots → board_html) so `scripts/parity.py`
can diff the WeasyPrint render against a Chromium render of the mockup stage.

Chart histories are reverse-mapped from the mockup's SVG y-coordinates: the
mockup's sparkline lives in the same 444x55 box with the same [1, 54] ink
range as `charts.py`, so solving `v(y) = hi - (y-1)*(hi-lo)/53` for each
stock reproduces the polyline point-for-point.

Two mockup cells are internally inconsistent (a design proposal, not live
data) and are absorbed by the parity tolerance:
- clock 15:52 LA cannot also be "0:08 until close" (that would be 18:52 NY);
  production picks a consistent `now` (15:52 LA ⇒ MARKET CLOSED).
- "TUE MAR 24 2025" is not a real date; production uses 2026 (a Tuesday),
  so the date line matches and only the year digit differs.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from server.market.provider import StockSnapshot
from server.models import DashboardDoc, Stock, Task

LA = ZoneInfo("America/Los_Angeles")

# 15:52 America/Los_Angeles on a Tuesday — market closed, date line "TUE MAR 24".
NOW = datetime(2026, 3, 24, 15, 52, tzinfo=LA)

# Mockup topline: (symbol, price, change %, baseline y, polyline y list).
_MOCKUP_STOCKS: tuple[tuple[str, float, float, int, tuple[int, ...]], ...] = (
    ("SPY", 435.62, 2.22, 17, (54, 49, 50, 44, 39, 41, 34, 27, 31, 22, 26, 17, 1)),
    ("QQQ", 340.32, 3.71, 22, (54, 49, 53, 44, 39, 41, 33, 27, 31, 22, 26, 22, 1)),
    ("FB", 203.63, 6.04, 20, (54, 48, 50, 39, 33, 35, 25, 19, 24, 14, 17, 20, 1)),
    ("USO", 68.28, -0.51, 48, (41, 33, 38, 16, 25, 9, 1, 12, 22, 15, 29, 48, 54)),
)

# charts.py ink range: [1, 54] within the 55 px box.
_Y_TOP = 1.0
_USABLE = 53.0


def _snapshot(
    symbol: str, price: float, pct: float, base_y: int, ys: tuple[int, ...]
) -> StockSnapshot:
    prev = price / (1 + pct / 100)
    ratio = (base_y - _Y_TOP) / _USABLE  # (hi - prev) / (hi - lo)
    if ys[-1] == 1:  # high is the last point → hi = price, solve lo
        hi = price
        lo = hi - (hi - prev) / ratio
    else:  # low is the last point → lo = price, solve hi
        lo = price
        hi = (prev - ratio * lo) / (1 - ratio)
    span = hi - lo
    history = tuple(hi - (y - _Y_TOP) * span / _USABLE for y in ys)
    return StockSnapshot(symbol=symbol, price=price, prev_close=prev, history=history)


def parity_doc() -> DashboardDoc:
    return DashboardDoc(
        stocks=[Stock(symbol=sym) for sym, *_ in _MOCKUP_STOCKS],
        tasks=[
            Task(title="Watch fed's rate hike", due="2026-03-16"),
            Task(title="Clean up room. Dude it's a whole month", due="2026-03-24"),
            Task(title="Learn Rust probably"),
            Task(title="Scan and backup documents"),
            Task(title="Do taxes", due="2027-04-15"),
        ],
    )


def parity_snapshots() -> dict[str, StockSnapshot]:
    return {
        sym: _snapshot(sym, price, pct, base_y, ys)
        for sym, price, pct, base_y, ys in _MOCKUP_STOCKS
    }
