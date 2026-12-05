"""Renderers (A-2): HTML → greyscale bitmap at the panel resolution.

`Renderer` is the interface commitment (ARCH §1.1 escape hatch); the engine is
an implementation detail:
- `WeasyPrintRenderer` — production: in-process HTML→PDF→pixmap, no browser.
- `ChromiumRenderer` (in `server/render/chromium.py`) — baseline oracle &
  fallback: headless one-shot `--screenshot`, sharing its mechanics with
  `scripts/gen_baseline.py`; never resident on the Pi.

Any failure raises; the scheduler keeps the last image on the panel (FR-21).
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Protocol, runtime_checkable

import pymupdf
from weasyprint import HTML

from server.render.bits import Bitmap, to_bitmap

__all__ = [
    "RENDER_TIMEOUT_S",
    "SUPERSAMPLE",
    "RenderError",
    "RenderTimeoutError",
    "Renderer",
    "WeasyPrintRenderer",
]

_log = logging.getLogger(__name__)

RENDER_TIMEOUT_S = 15.0
# WeasyPrint maps CSS px -> PDF pt at 0.75; rasterizing at 96 dpi lands exactly
# on panel px (800x480 CSS = 600x360 pt = 800x480 px).
_DPI = 96
# Supersampling factor: rasterize at 3x and filter down, so diagonals and small
# type downscale into smooth anti-aliased grey edges instead of hard jags
# (owner feedback: 1:1 hard edges made textures zig-zag and text unreadable).
# Shared with the Chromium path (`server/render/chromium.py`).
SUPERSAMPLE = 3


class RenderError(RuntimeError):
    """Any render failure — caller keeps the last image (FR-21)."""


class RenderTimeoutError(RenderError):
    """The render exceeded its hard timeout."""


@runtime_checkable
class Renderer(Protocol):
    """HTML string in, greyscale bitmap at (width, height) out."""

    def render(self, html: str, width: int, height: int) -> Bitmap: ...


class WeasyPrintRenderer:
    def __init__(self, base_url: Path, timeout_s: float = RENDER_TIMEOUT_S) -> None:
        self._base_url = base_url
        self._timeout = timeout_s
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="render")

    def render(self, html: str, width: int, height: int) -> Bitmap:
        try:
            future = self._pool.submit(self._render_sync, html, width, height)
            pix = future.result(timeout=self._timeout)
        except TimeoutError as exc:
            raise RenderTimeoutError(f"render exceeded {self._timeout}s") from exc
        except Exception as exc:
            raise RenderError(str(exc)) from exc
        if (pix.width, pix.height) != (width * SUPERSAMPLE, height * SUPERSAMPLE):
            raise RenderError(
                f"rendered {pix.width}x{pix.height}, expected "
                f"{width * SUPERSAMPLE}x{height * SUPERSAMPLE}"
            )
        return to_bitmap(pix, (width, height))

    def _render_sync(self, html: str, width: int, height: int) -> pymupdf.Pixmap:
        doc = HTML(string=html, base_url=str(self._base_url)).render()
        pdf = doc.write_pdf()
        # pymupdf 2.x is py.typed but ships an unannotated Document ctor —
        # explained suppression (NFR-8); everything downstream stays typed.
        with pymupdf.Document(  # type: ignore[no-untyped-call]
            stream=pdf, filetype="pdf"
        ) as pdf_doc:
            page = pdf_doc[0]
            pix: pymupdf.Pixmap = page.get_pixmap(dpi=_DPI * SUPERSAMPLE)
            return pix
