"""Chart geometry tests (TODO 3.2): per-period semantics, presentation attrs."""

from __future__ import annotations

import re

import pytest

from server.market.provider import StockSnapshot
from server.models import ChartPeriod
from server.render.charts import SPARK_H, SPARK_W, _fmt, sparkline_svg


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
    for period in (ChartPeriod.D5, ChartPeriod.M1):
        snap = StockSnapshot(symbol="A", price=19.0, prev_close=None, history=hist)
        svg = sparkline_svg(snap, period)
        assert svg is not None
        assert "stroke-dasharray" not in svg
        assert "<path" not in svg
        assert "<polyline" in svg


def test_y_range_spans_low_to_high() -> None:
    hist = (5.0, 15.0, 10.0)
    snap = StockSnapshot(symbol="A", price=10.0, prev_close=None, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.D5)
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


def test_draw_fraction_stops_at_session_progress() -> None:
    # FR-1: mid-session the newest point must land at draw_fraction * SPARK_W,
    # not at the right edge (matches the header progress bar, as in the original).
    hist = (2.0, 3.0, 4.0, 5.0)
    snap = StockSnapshot(symbol="A", price=5.0, prev_close=1.0, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.D1, draw_fraction=0.5)
    assert svg is not None
    points = re.search(r'points="([^"]+)"', svg)
    assert points is not None
    xs = [float(pair.split(",")[0]) for pair in points.group(1).split()]
    assert xs[-1] == pytest.approx(SPARK_W / 2)
    assert all(0 <= x <= SPARK_W / 2 + 1e-9 for x in xs)
    # the solid fill must also stop at the newest point, not at SPARK_W
    fill = re.search(r'<path d="([^"]+)"', svg)
    assert fill is not None
    assert f"L{_fmt(SPARK_W / 2)}," in fill.group(1)


def test_draw_fraction_full_by_default() -> None:
    hist = (2.0, 3.0, 4.0, 5.0)
    snap = StockSnapshot(symbol="A", price=5.0, prev_close=1.0, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.D1)
    assert svg is not None
    points = re.search(r'points="([^"]+)"', svg)
    assert points is not None
    xs = [float(pair.split(",")[0]) for pair in points.group(1).split()]
    assert xs[-1] == pytest.approx(SPARK_W)


def test_draw_fraction_is_clamped() -> None:
    hist = (2.0, 3.0)
    snap = StockSnapshot(symbol="A", price=3.0, prev_close=1.0, history=hist)
    for fraction in (-1.0, 2.0):
        svg = sparkline_svg(snap, ChartPeriod.D1, draw_fraction=fraction)
        assert svg is not None
        points = re.search(r'points="([^"]+)"', svg)
        assert points is not None
        xs = [float(pair.split(",")[0]) for pair in points.group(1).split()]
        assert min(xs) >= 0.0 and max(xs) <= SPARK_W


def test_box_height_follows_argument() -> None:
    # Q2.2: the board passes BoardMetrics.spark_h; a custom box must move
    # the viewBox and every y coordinate with it.
    hist = (5.0, 15.0, 10.0)
    snap = StockSnapshot(symbol="A", price=10.0, prev_close=None, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.D5, box_h=110)
    assert svg is not None
    assert f'viewBox="0 0 {SPARK_W} 110"' in svg
    points = re.search(r'points="([^"]+)"', svg)
    assert points is not None
    ys = [float(pair.split(",")[1]) for pair in points.group(1).split()]
    assert all(0 <= y <= 110 for y in ys)


def test_default_box_matches_board_metric() -> None:
    # The default box must equal the board's metric, so standalone callers
    # (tests, fixtures) can't drift from the settled composition.
    from server.render.board import BoardMetrics

    assert BoardMetrics().spark_h == SPARK_H


def test_polyline_point_count_matches_history() -> None:
    hist = tuple(float(i) for i in range(13))
    snap = StockSnapshot(symbol="A", price=12.0, prev_close=None, history=hist)
    svg = sparkline_svg(snap, ChartPeriod.M1)
    assert svg is not None
    points = re.search(r'points="([^"]+)"', svg)
    assert points is not None
    assert len(points.group(1).split()) == 13
