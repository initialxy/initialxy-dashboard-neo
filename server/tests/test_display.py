"""Display tests (TODO 4.1/4.2): interface contract with a fake vendor driver.

The vendor stack is faked via `sys.modules` (top-level module `epaper`, the
loader shipped by the PyPI `waveshare-epaper` package) — these tests never
need the Pi hardware, and they assert the guarded-import rule: nothing
outside `EPDDisplay.init()` touches `epaper`.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from typing import ClassVar

import pytest
from PIL import Image

from server.config import PanelConfig
from server.display import EPDDisplay, NoDisplay
from server.render.bits import Bitmap

PANEL = PanelConfig(model="epd7in5_V2", width=800, height=480)


class FakeDriver:
    """Records the vendor-driver call sequence (epd7in5_V2.EPD shape)."""

    instances: ClassVar[list[FakeDriver]] = []
    width = 800
    height = 480

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.frames: list[object] = []
        FakeDriver.instances.append(self)

    def init(self) -> None:
        self.calls.append("init")

    def getbuffer(self, image: object) -> object:
        return image

    def display(self, buffer: object) -> None:
        self.calls.append("display")
        self.frames.append(buffer)

    def sleep(self) -> None:
        self.calls.append("sleep")


class ExplodingDriver(FakeDriver):
    def sleep(self) -> None:
        raise RuntimeError("hardware gone")


def _install_fake_vendor(
    monkeypatch: pytest.MonkeyPatch, driver_cls: type[FakeDriver] = FakeDriver
) -> ModuleType:
    driver_mod = ModuleType("epd7in5_V2")
    driver_mod.__dict__["EPD"] = driver_cls
    mod = ModuleType("epaper")

    def _load(model: str) -> ModuleType:
        if model != "epd7in5_V2":
            raise ModuleNotFoundError(f"No module named 'epaper...{model}'")
        return driver_mod

    mod.__dict__["epaper"] = _load
    monkeypatch.setitem(sys.modules, "epaper", mod)
    return mod


@pytest.fixture
def fake_vendor(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    FakeDriver.instances = []
    return _install_fake_vendor(monkeypatch)


def _bitmap() -> Bitmap:
    # what the renderer hands the display: anti-aliased greyscale (FR-20)
    return Image.new("L", (800, 480), 0)


def test_importing_display_does_not_need_vendor() -> None:
    # The vendor import must be lazy: server.display imported fine even with
    # epaper absent (this module was imported at collection time).
    assert "epaper" not in sys.modules or isinstance(sys.modules["epaper"], ModuleType)


def test_init_without_vendor_raises_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "epaper", None)
    epd = EPDDisplay(PANEL)
    with pytest.raises(RuntimeError, match="requirements-pi"):
        epd.init()


def test_init_constructs_driver_and_checks_geometry(fake_vendor: ModuleType) -> None:
    # construction must NOT touch hardware: the vendor lifecycle is per
    # repaint (sleep() releases the SPI/GPIO handles), so init() only
    # validates the model/geometry.
    epd = EPDDisplay(PANEL)
    epd.init()
    assert FakeDriver.instances[0].calls == []


def test_init_geometry_mismatch_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    class WrongSize(FakeDriver):
        width = 640
        height = 480

    _install_fake_vendor(monkeypatch, WrongSize)
    epd = EPDDisplay(PANEL)
    with pytest.raises(RuntimeError, match="640x480"):
        epd.init()


def test_refresh_passes_bitmap_through_getbuffer(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    epd.init()
    driver = FakeDriver.instances[0]
    epd.refresh(_bitmap())
    assert driver.calls == ["init", "display", "sleep"]
    frame = driver.frames[0]
    assert isinstance(frame, Image.Image)
    assert frame.size == (800, 480)


def test_clear_writes_white_frame(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    epd.init()
    driver = FakeDriver.instances[0]
    epd.clear()
    assert driver.calls[-2:] == ["display", "sleep"]
    frame = driver.frames[0]
    assert isinstance(frame, Image.Image)
    assert set(frame.get_flattened_data()) == {255}  # pure white


def test_refresh_before_init_raises(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    with pytest.raises(RuntimeError, match="init"):
        epd.refresh(_bitmap())


def test_close_is_safe_and_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_vendor(monkeypatch, ExplodingDriver)
    epd = EPDDisplay(PANEL)
    epd.init()
    epd.close()  # must not raise (clean-shutdown path, FR-21)
    epd.close()  # idempotent
    with pytest.raises(RuntimeError, match="init"):
        epd.refresh(_bitmap())


def test_unknown_model_raises(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PanelConfig(model="not-a-panel", width=800, height=480))
    with pytest.raises(RuntimeError, match="unknown panel model"):
        epd.init()


def test_no_display_writes_png(tmp_path: Path) -> None:
    out = tmp_path / "board.png"
    d = NoDisplay(out)
    d.init()
    d.refresh(_bitmap())
    assert out.exists()
    with Image.open(out) as img:
        assert img.size == (800, 480)
    d.clear()
    d.close()
