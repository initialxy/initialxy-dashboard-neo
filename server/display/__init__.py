"""Display controller (A-1) — the one fixed tech component.

Everything talks to a `Display`, never to the hardware. The vendor driver
(`waveshare_epaper`) is imported **guarded/lazily** inside `EPDDisplay` so dev
boxes and CI never need it (ARCH §2). `NoDisplay` writes PNGs for dev, CI and
the `--no-display` mode.

Power-safe behavior (FR-21): `clear()` whites the panel on clean shutdown;
crashes/power loss simply keep the last image (e-ink retains); `refresh()` is
a single full-screen write — never partial.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Protocol, runtime_checkable

from server.config import PanelConfig
from server.render.bits import Bitmap

__all__ = ["Display", "EPDDisplay", "NoDisplay"]

_log = logging.getLogger(__name__)


class _VendorDriver(Protocol):
    """The slice of the vendor driver API we use (kept typed, not Any)."""

    def init(self, width: int, height: int) -> None: ...

    def getbuffer(self, image: object) -> object: ...

    def display(self, buffer: object) -> None: ...

    def close(self) -> None: ...


@runtime_checkable
class Display(Protocol):
    """The panel contract (A-1): init, buffer+refresh, clear, close."""

    def init(self) -> None: ...

    def refresh(self, bitmap: Bitmap) -> None: ...

    def clear(self) -> None: ...

    def close(self) -> None: ...


class NoDisplay:
    """PNG writer stand-in for the panel (dev/CI/`--no-display`)."""

    def __init__(self, out_path: Path) -> None:
        self._out = out_path
        self._out.parent.mkdir(parents=True, exist_ok=True)

    def init(self) -> None:
        return None

    def refresh(self, bitmap: Bitmap) -> None:
        bitmap.save(self._out)
        _log.info("board written to %s", self._out)

    def clear(self) -> None:
        return None

    def close(self) -> None:
        return None


class EPDDisplay:
    """Waveshare e-paper via the vendor driver (the fixed component).

    The vendor import happens in `init()` only — constructing this class on a
    dev box is safe. Model + resolution come from `config.json` (FR-23).
    """

    def __init__(self, panel: PanelConfig) -> None:
        self._panel = panel
        self._epd: _VendorDriver | None = None

    def init(self) -> None:
        try:
            import waveshare_epaper  # type: ignore[import-not-found]  # vendor driver: Pi-only, installed via requirements-pi.txt
        except ImportError as exc:
            raise RuntimeError(
                "waveshare_epaper not installed — this is a Pi-only dependency "
                "(server/requirements-pi.txt)"
            ) from exc
        # `waveshare-7.5` → vendor class attribute `waveshare_7_5`; the model
        # string is config, so a panel swap is a config edit (FR-23).
        model_attr = self._panel.model.replace("-", "_").replace(".", "_")
        cls = getattr(waveshare_epaper, model_attr, None)
        if cls is None:
            raise RuntimeError(f"unknown panel model: {self._panel.model!r}")
        driver: _VendorDriver = cls(reset=True)
        driver.init(self._panel.width, self._panel.height)
        self._epd = driver

    def refresh(self, bitmap: Bitmap) -> None:
        epd = self._epd
        if epd is None:
            raise RuntimeError("EPDDisplay.init() not called")
        epd.display(epd.getbuffer(bitmap))

    def clear(self) -> None:
        epd = self._epd
        if epd is None:
            return
        from PIL import Image  # local import: keeps module import light

        white = Image.new("1", (self._panel.width, self._panel.height), 255)
        epd.display(epd.getbuffer(white))
        _log.info("panel cleared to white")

    def close(self) -> None:
        epd = self._epd
        if epd is not None:
            try:
                epd.close()
            except Exception:
                _log.warning("epd close failed", exc_info=True)
            self._epd = None
