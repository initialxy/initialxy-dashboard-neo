"""Chart geometry tests (TODO 3.2): per-period semantics, presentation attrs."""

from __future__ import annotations

import re

from server.market.provider import StockSnapshot
from server.models import ChartPeriod
from server.render.charts import SPARK_H, SPARK_W, sparkline_svg


def _svg_attrs(svg: str) -> None:
    """No CSS-class styling may appear (WeasyPrint ignores it — ARCH §1.2)."""
    assert 'class="' not in svg
    assert "<style" not in svg


def test_no_data_returns_none() -> None:
    assert sparkline_svg(None, ChartPeriod.D1) is None
    empty = StockSnapshot(symbol="X", price=0.0, prev_close=1.0, history=())
    assert sparkline_svg(empty, ChartPeriod.D1) is None


def test_1d_has_baseline_and_fill() -> None:
    snap = StockSnapshot(symbol="A", price=110.0, prev_close=100.0, history=(100.0, 105.0, 110.0))
    svg = sparkline_svg(snap, ChartPeriod.D1)
    assert svg is not None
    _svg_attrs(svg)
    assert 'stroke-dasharray="1 5"' in svg  # dotted prev-close baseline
    assert "<path" in svg  # solid fill between line and baseline
    assert 'fill="#000"' in svg
    assert f'viewBox="0 0 {SPARK_W} {SPARK_H}"' in svg
    assert 'preserveAspectRatio="none"' in svg


def test_7d_30d_no_baseline_no_fill() -> None:
    hist = tuple(10.0 + i for i in range(10))
    for period in (ChartPeriod.D7, ChartPeriod.D30):
        snap = StockSnapshot(symbol="A", price=19.0, prev_close=None, history=hist)
        svg = sparkline_svg(snap, period)
        assert svg is not None
        assert "stroke-dasharray" not in svg
        assert "<path" not in svg
        assert "<polyline" in svg


def test_y_range_spans_low_to_high() -> None:
    hist = (5.0, 15.0, 10.0)
    snap = StockSnapshot(symbol="A", price=10.0, prev_close=None, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.D7)
    assert svg is not None
    points = re.search(r'points="([^"]+)"', svg)
    assert points is not None
    ys = [float(pair.split(",")[1]) for pair in points.group(1).split()]
    assert all(0 <= y <= SPARK_H for y in ys)
    # lowest value (5) -> largest y (bottom), highest (15) -> smallest y (top)
    assert ys.index(min(ys)) == 1 and ys.index(max(ys)) == 0


def test_flat_history_stays_in_box() -> None:
    snap = StockSnapshot(symbol="A", price=7.0, prev_close=7.0, history=(7.0, 7.0, 7.0))
    svg = sparkline_svg(snap, ChartPeriod.D1)
    assert svg is not None
    for y in (float(m) for m in re.findall(r"y1=\"([\d.]+)\"", svg)):
        assert 0 <= y <= SPARK_H


def test_polyline_point_count_matches_history() -> None:
    hist = tuple(float(i) for i in range(13))
    snap = StockSnapshot(symbol="A", price=12.0, prev_close=None, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.D30)
    assert svg is not None
    points = re.search(r'points="([^"]+)"', svg)
    assert points is not None
    assert len(points.group(1).split()) == 13
