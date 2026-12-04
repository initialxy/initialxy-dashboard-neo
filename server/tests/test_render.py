"""Renderer & bits tests (TODO 3.4): exact pixel dims, timeout, greyscale mode."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from server.config import load_config
from server.models import DashboardDoc, Settings, Stock, Task
from server.render.bits import to_bitmap, to_bitmap_image
from server.render.board import TEMPLATE_DIR, board_html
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


def test_board_html_end_to_end() -> None:
    config = load_config(REPO / "config.json")
    doc = DashboardDoc(
        stocks=[Stock(symbol="AAPL")],
        tasks=[Task(title="t", due=None)],
        settings=Settings(),
    )
    from datetime import datetime
    from zoneinfo import ZoneInfo

    html = board_html(
        doc, {}, datetime(2025, 3, 24, 15, 52, tzinfo=ZoneInfo("America/Los_Angeles")), config
    )
    assert "AAPL" in html
    assert "NO DATA" in html
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    bitmap = renderer.render(html, config.panel.width, config.panel.height)
    assert bitmap.size == (800, 480)
