"""Chromium oracle tests (Q2.1): the shared shot mechanics actually render.

Skipped where no Chromium binary exists (the dev box may lack one; CI's
python job doesn't install it — the parity gate runs WeasyPrint only).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from server.render.chromium import ChromiumRenderer, chromium_screenshot, find_chrome
from server.render.renderer import SUPERSAMPLE, RenderError

needs_chromium = pytest.mark.skipif(
    shutil.which("google-chrome-stable") is None and shutil.which("chromium") is None,
    reason="no Chromium binary on this machine",
)

_BLACK_BOX = (
    "<html><body style='margin:0;background:#fff'>"
    "<div style='width:100px;height:100px;background:#000'></div>"
    "</body></html>"
)


@needs_chromium
def test_chromium_screenshot_renders_supersampled(tmp_path: Path) -> None:
    out = tmp_path / "shot.png"
    shot = chromium_screenshot(_BLACK_BOX, out, 80, 60)
    assert shot.size == (80 * SUPERSAMPLE, 60 * SUPERSAMPLE)
    assert shot.mode == "RGB"
    assert out.exists()
    # the black box must actually have inked
    assert min(shot.convert("L").getdata()) < 128


@needs_chromium
def test_chromium_renderer_returns_greyscale_bitmap_at_size() -> None:
    renderer = ChromiumRenderer()
    bitmap = renderer.render(_BLACK_BOX, 80, 60)
    assert bitmap.size == (80, 60)
    assert bitmap.mode == "L"  # greyscale — the panel driver binarizes (FR-20)


def test_find_chrome_raises_when_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(RenderError):
        find_chrome()
