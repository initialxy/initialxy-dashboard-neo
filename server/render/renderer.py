"""Renderers (A-2): HTML → greyscale bitmap at the panel resolution.

`Renderer` is the interface commitment (ARCH §1.1 escape hatch); the engine is
an implementation detail:
- `WeasyPrintRenderer` — production: in-process HTML→PDF→pixmap, no browser.
- `ChromiumRenderer` — baseline oracle & fallback: headless one-shot
  `--screenshot` with profile/cache on a temp dir (never resident on the Pi).

Any failure raises; the scheduler keeps the last image on the panel (FR-21).
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Protocol, runtime_checkable

import pymupdf
from PIL import Image
from weasyprint import HTML

from server.render.bits import Bitmap, to_bitmap, to_bitmap_image

__all__ = [
    "ChromiumRenderer",
    "RenderError",
    "RenderTimeoutError",
    "Renderer",
    "WeasyPrintRenderer",
]

_log = logging.getLogger(__name__)

_RENDER_TIMEOUT_S = 15.0
# WeasyPrint maps CSS px -> PDF pt at 0.75; rasterizing at 96 dpi lands exactly
# on panel px (800x480 CSS = 600x360 pt = 800x480 px).
_DPI = 96
# Supersampling factor: rasterize at 3x and filter down, so diagonals and small
# type downscale into smooth anti-aliased grey edges instead of hard jags
# (owner feedback: 1:1 hard edges made textures zig-zag and text unreadable).
_SUPERSAMPLE = 3


class RenderError(RuntimeError):
    """Any render failure — caller keeps the last image (FR-21)."""


class RenderTimeoutError(RenderError):
    """The render exceeded its hard timeout."""


@runtime_checkable
class Renderer(Protocol):
    """HTML string in, greyscale bitmap at (width, height) out."""

    def render(self, html: str, width: int, height: int) -> Bitmap: ...


class WeasyPrintRenderer:
    def __init__(self, base_url: Path, timeout_s: float = _RENDER_TIMEOUT_S) -> None:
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
        if (pix.width, pix.height) != (width * _SUPERSAMPLE, height * _SUPERSAMPLE):
            raise RenderError(
                f"rendered {pix.width}x{pix.height}, expected "
                f"{width * _SUPERSAMPLE}x{height * _SUPERSAMPLE}"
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
            pix: pymupdf.Pixmap = page.get_pixmap(dpi=_DPI * _SUPERSAMPLE)
            return pix


class ChromiumRenderer:
    """Baseline oracle / fallback — headless one-shot screenshot (ARCH §4.2).

    Renders via a `file://` URL; profile and cache live in a temp dir so
    nothing lingers (and this never runs on the Pi in steady state).
    """

    def __init__(self, timeout_s: float = _RENDER_TIMEOUT_S) -> None:
        self._timeout = timeout_s
        chrome = shutil.which("google-chrome-stable") or shutil.which("chromium")
        if chrome is None:
            raise RenderError("no Chromium binary found for the oracle renderer")
        self._chrome: str = chrome

    def render(self, html: str, width: int, height: int) -> Bitmap:
        with tempfile.TemporaryDirectory(prefix="dash-neo-oracle-") as tmp:
            page_path = Path(tmp) / "board.html"
            page_path.write_text(html, encoding="utf-8")
            out = Path(tmp) / "shot.png"
            cmd = [
                self._chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                # supersampled like the WeasyPrint path, then filtered down
                f"--force-device-scale-factor={_SUPERSAMPLE}",
                f"--user-data-dir={tmp}/profile",
                f"--window-size={width},{height}",
                f"--screenshot={out}",
                f"file://{page_path}",
            ]
            try:
                subprocess.run(
                    cmd,
                    check=True,
                    capture_output=True,
                    timeout=self._timeout,
                )
            except subprocess.TimeoutExpired as exc:
                raise RenderTimeoutError(f"chromium render exceeded {self._timeout}s") from exc
            except subprocess.CalledProcessError as exc:
                raise RenderError(f"chromium render failed: {exc.stderr[-500:]}") from exc
            with Image.open(out) as shot:
                if shot.size != (width * _SUPERSAMPLE, height * _SUPERSAMPLE):
                    raise RenderError(
                        f"chromium rendered {shot.size[0]}x{shot.size[1]}, "
                        f"expected {width * _SUPERSAMPLE}x{height * _SUPERSAMPLE}"
                    )
                return to_bitmap_image(shot.convert("RGB"), (width, height))
