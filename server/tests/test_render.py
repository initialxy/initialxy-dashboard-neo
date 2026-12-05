"""Renderer & bits tests (TODO 3.4): exact pixel dims, timeout, greyscale mode."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from server.config import load_config
from server.market.provider import StockSnapshot
from server.models import ChartPeriod, ClockFormat, DashboardDoc, Settings, Stock, Task
from server.render.bits import to_bitmap, to_bitmap_image
from server.render.board import MAX_STOCKS, MAX_TASKS, TEMPLATE_DIR, board_html
from server.render.charts import SPARK_W
from server.render.renderer import RenderError, RenderTimeoutError, WeasyPrintRenderer

REPO = Path(__file__).resolve().parents[2]

_MIN_HTML = """<!doctype html><html><head><style>
@page{size:800px 480px;margin:0} body{margin:0;background:#fff;color:#000}
</style></head><body><div style="width:800px;height:480px">hi</div></body></html>"""


def test_renders_exact_panel_dims() -> None:
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    bitmap = renderer.render(_MIN_HTML, 800, 480)
    assert bitmap.size == (800, 480)
    assert bitmap.mode == "L"


def test_to_bitmap_preserves_greyscale() -> None:
    # FR-20: the pipeline must NOT binarize — anti-aliased grey survives for
    # the panel driver to resolve; the vendor getbuffer() does the 1-bit step.
    pdf = WeasyPrintRenderer(base_url=TEMPLATE_DIR)._render_sync(_MIN_HTML, 800, 480)
    img = to_bitmap(pdf)
    assert img.mode == "L"
    grey = Image.new("RGB", (10, 10), (128, 128, 128))
    assert to_bitmap_image(grey).getpixel((0, 0)) == 128


def test_timeout_raises_and_nothing_partial() -> None:
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR, timeout_s=0.0001)
    with pytest.raises(RenderTimeoutError):
        renderer.render(_MIN_HTML, 800, 480)


def test_size_mismatch_raises() -> None:
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    with pytest.raises(RenderError):
        renderer.render(_MIN_HTML, 640, 320)  # page is 800x480 -> mismatch


def test_board_chart_partial_draw_while_market_open() -> None:
    # FR-1: 1D mid-session, the chart's newest point lands at the session
    # progress fraction of the chart box — same fraction as the header bar.
    config = load_config(REPO / "config.json")
    doc = DashboardDoc(
        stocks=[Stock(symbol="AAPL")],
        tasks=[],
        settings=Settings(chart_period=ChartPeriod.D1),
    )
    ny = ZoneInfo("America/New_York")
    # 12:45 NY ⇒ 3:15 of 6:30 elapsed ⇒ 50% session progress
    snap = StockSnapshot(
        symbol="AAPL", price=105.0, prev_close=100.0, history=(100.0, 102.0, 105.0)
    )
    html = board_html(doc, {"AAPL": snap}, datetime(2025, 3, 24, 12, 45, tzinfo=ny), config)
    xs = [
        float(pair.split(",")[0])
        for pair in re.search(r'points="([^"]+)"', html).group(1).split()  # type: ignore[union-attr]
    ]
    assert xs[-1] == pytest.approx(SPARK_W / 2, abs=1.0)


def test_capacity_matches_frontend() -> None:
    # Q4.4 drift guard: the board slices doc.stocks/tasks at MAX_STOCKS /
    # MAX_TASKS (FR-3, the board can't scroll) while the editor advertises
    # the same capacities from frontend/src/lib/board.ts — if the two drift,
    # the editor would allow adds the board silently drops (contract bug).
    src = (REPO / "frontend" / "src" / "lib" / "board.ts").read_text(encoding="utf-8")

    def ts_const(name: str) -> int:
        match = re.search(rf"export const {name} = (\d+);", src)
        assert match is not None, f"{name} missing from frontend/src/lib/board.ts"
        return int(match.group(1))

    assert ts_const("MAX_STOCKS") == MAX_STOCKS
    assert ts_const("MAX_TASKS") == MAX_TASKS


def test_board_vocabulary_matches_editor_formats() -> None:
    # Q7.3: the board's visual vocabulary is shared with the editor
    # (change-chip.tsx / due-pill.tsx) — the exact strings are tabulated in
    # docs/EDITOR_UI.md; changing one side's format must fail here (or in the
    # frontend suite once 5.4 lands).
    config = load_config(REPO / "config.json")
    la = ZoneInfo("America/Los_Angeles")
    now = datetime(2025, 3, 24, 15, 52, tzinfo=la)
    doc = DashboardDoc(
        stocks=[Stock(symbol="UP"), Stock(symbol="DOWN")],
        tasks=[
            Task(title="today", due="2025-03-24"),
            Task(title="overdue", due="2025-03-23"),
            Task(title="later", due="2025-03-25"),
        ],
        settings=Settings(),
    )
    snaps = {
        "UP": StockSnapshot(symbol="UP", price=102.22, prev_close=100.0, history=(100.0,)),
        "DOWN": StockSnapshot(symbol="DOWN", price=99.49, prev_close=100.0, history=(100.0,)),
    }
    html = board_html(doc, snaps, now, config)
    assert "▲ 2.22%" in html  # ChangeChip: up
    assert "▼ 0.51%" in html  # ChangeChip: down
    assert "MAR 24" in html  # DuePill: today
    assert "MAR 23" in html  # DuePill: overdue (state handled separately)
    assert "MAR 25" in html  # DuePill: future
    assert "15:52" in html  # 24h clock (Settings default)

    doc_12h = doc.model_copy(update={"settings": Settings(clock_format=ClockFormat.H12)})
    html_12h = board_html(doc_12h, snaps, now, config)
    assert "3:52 PM" in html_12h  # 12h clock, no leading zero


def test_board_html_end_to_end() -> None:
    config = load_config(REPO / "config.json")
    doc = DashboardDoc(
        stocks=[Stock(symbol="AAPL")],
        tasks=[Task(title="t", due=None)],
        settings=Settings(),
    )
    html = board_html(
        doc, {}, datetime(2025, 3, 24, 15, 52, tzinfo=ZoneInfo("America/Los_Angeles")), config
    )
    assert "AAPL" in html
    assert "NO DATA" in html
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    bitmap = renderer.render(html, config.panel.width, config.panel.height)
    assert bitmap.size == (800, 480)


def test_long_task_title_is_not_clamped() -> None:
    # Owner decision after the drive-through: the old 46-char server clamp cut
    # titles long before the row layout ran out of room. Long titles now wrap
    # inside the row and are clipped by overflow:hidden — no ellipsis, no
    # -webkit-line-clamp (invalid CSS in WeasyPrint anyway).
    config = load_config(REPO / "config.json")
    title = "Clean up room. Dude it's a whole month that keeps piling up"
    doc = DashboardDoc(
        stocks=[],
        tasks=[Task(title=title, due=None)],
        settings=Settings(),
    )
    html = board_html(
        doc, {}, datetime(2025, 3, 24, 15, 52, tzinfo=ZoneInfo("America/Los_Angeles")), config
    )
    assert "Clean up room. Dude it&#39;s a whole month that keeps piling up" in html
    assert "…" not in html
    template = (REPO / "server" / "render" / "template" / "board.html.j2").read_text()
    txt_rule = template.split(".task .txt{", 1)[1].split("}", 1)[0]
    assert "overflow:hidden" in txt_rule
    assert "line-clamp" not in txt_rule
