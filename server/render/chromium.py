"""Shared headless-Chromium shot mechanics (Q2.1) — one flag list, one place.

`ChromiumRenderer` (the oracle/fallback, ARCH §4.2) and `scripts/gen_baseline.py`
(the tool that regenerates the committed parity baseline) used to assemble
their own Chromium commands with slightly different flags — silent drift
between the oracle and the baseline generator. Both now go through
`chromium_screenshot`: binary lookup, flags, temp profile, timeout, output
validation live here exactly once.

This module is design-time/CI tooling only: nothing in the production
render path (WeasyPrint) or on the Pi touches it.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from server.render.bits import Bitmap, to_bitmap_image
from server.render.renderer import RENDER_TIMEOUT_S, SUPERSAMPLE, RenderError, RenderTimeoutError

__all__ = ["ChromiumRenderer", "chromium_screenshot", "find_chrome"]


def find_chrome() -> str:
    """Locate a Chromium binary; raise `RenderError` when there is none."""
    chrome = shutil.which("google-chrome-stable") or shutil.which("chromium")
    if chrome is None:
        raise RenderError("no Chromium binary found")
    return chrome


def chromium_screenshot(
    html: str,
    out: Path,
    width: int,
    height: int,
    *,
    scale: int = SUPERSAMPLE,
    timeout_s: float = RENDER_TIMEOUT_S,
    virtual_time_budget_ms: int | None = None,
) -> Bitmap:
    """One-shot headless screenshot of `html` into `out`, downscaled.

    The profile and the page live in a temp dir (nothing lingers); the
    returned image is the raw supersampled shot (RGB). The size check
    (`width*scale` x `height*scale`) happens here so callers get it for
    free. `virtual_time_budget_ms` lets webfonts settle (baseline regen).
    """
    chrome = find_chrome()
    with tempfile.TemporaryDirectory(prefix="dash-neo-chromium-") as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html, encoding="utf-8")
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            # supersampled, then filtered down by the caller — baseline and
            # production share the same edge treatment
            f"--force-device-scale-factor={scale}",
            f"--user-data-dir={tmp}/profile",
            f"--window-size={width},{height}",
        ]
        if virtual_time_budget_ms is not None:
            cmd.append(f"--virtual-time-budget={virtual_time_budget_ms}")
        cmd += [f"--screenshot={out}", f"file://{page}"]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=timeout_s)
        except subprocess.TimeoutExpired as exc:
            raise RenderTimeoutError(f"chromium render exceeded {timeout_s}s") from exc
        except subprocess.CalledProcessError as exc:
            stderr = exc.stderr.decode(errors="replace") if exc.stderr else ""
            raise RenderError(f"chromium render failed: {stderr[-500:]}") from exc
    expected = (width * scale, height * scale)
    with Image.open(out) as shot:
        if shot.size != expected:
            raise RenderError(
                f"chromium rendered {shot.size[0]}x{shot.size[1]}, "
                f"expected {expected[0]}x{expected[1]}"
            )
        return shot.convert("RGB")


class ChromiumRenderer:
    """Baseline oracle / fallback — headless one-shot screenshot (ARCH §4.2).

    Thin wrapper over the shared `chromium_screenshot` mechanics (the same
    code path `scripts/gen_baseline.py` uses to regenerate the committed
    parity baseline — the two can no longer drift). Supports the
    virtual-time-budget option so webfonts settle, like the baseline regen.
    """

    def __init__(
        self, timeout_s: float = RENDER_TIMEOUT_S, virtual_time_budget_ms: int | None = None
    ) -> None:
        self._timeout = timeout_s
        self._virtual_time_budget_ms = virtual_time_budget_ms
        find_chrome()  # fail fast at composition time if the binary is absent

    def render(self, html: str, width: int, height: int) -> Bitmap:
        with tempfile.TemporaryDirectory(prefix="dash-neo-oracle-") as tmp:
            out = Path(tmp) / "shot.png"
            shot = chromium_screenshot(
                html,
                out,
                width,
                height,
                timeout_s=self._timeout,
                virtual_time_budget_ms=self._virtual_time_budget_ms,
            )
            return to_bitmap_image(shot, (width, height))
