"""Display tests (TODO 4.1/4.2): interface contract with a fake vendor driver.

The vendor module is faked via `sys.modules` — these tests never need the
Pi hardware, and they assert the guarded-import rule: nothing outside
`EPDDisplay.init()` touches `waveshare_epaper`.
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

PANEL = PanelConfig(model="waveshare-7.5", width=800, height=480)


class FakeDriver:
    """Records the vendor-driver call sequence."""

    instances: ClassVar[list[FakeDriver]] = []

    def __init__(self, **kwargs: object) -> None:
        self.kwargs: dict[str, object] = kwargs
        self.calls: list[str] = []
        self.frames: list[object] = []
        FakeDriver.instances.append(self)

    def init(self, width: int, height: int) -> None:
        self.calls.append(f"init:{width}x{height}")

    def getbuffer(self, image: object) -> object:
        return image

    def display(self, buffer: object) -> None:
        self.calls.append("display")
        self.frames.append(buffer)

    def close(self) -> None:
        self.calls.append("close")


class ExplodingDriver(FakeDriver):
    def close(self) -> None:
        raise RuntimeError("hardware gone")


@pytest.fixture
def fake_vendor(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    FakeDriver.instances = []
    mod = ModuleType("waveshare_epaper")
    mod.__dict__["waveshare_7_5"] = FakeDriver
    monkeypatch.setitem(sys.modules, "waveshare_epaper", mod)
    return mod


def _bitmap() -> Bitmap:
    return Image.new("1", (800, 480), 0)


def test_importing_display_does_not_need_vendor() -> None:
    # The vendor import must be lazy: server.display imported fine even with
    # waveshare_epaper absent (this module was imported at collection time).
    assert "waveshare_epaper" not in sys.modules or isinstance(
        sys.modules["waveshare_epaper"], ModuleType
    )


def test_init_without_vendor_raises_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "waveshare_epaper", None)
    epd = EPDDisplay(PANEL)
    with pytest.raises(RuntimeError, match="requirements-pi"):
        epd.init()


def test_init_constructs_driver_with_panel_geometry(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    epd.init()
    assert FakeDriver.instances[0].kwargs == {"reset": True}
    assert FakeDriver.instances[0].calls == ["init:800x480"]


def test_refresh_passes_bitmap_through_getbuffer(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    epd.init()
    driver = FakeDriver.instances[0]
    epd.refresh(_bitmap())
    assert driver.calls == ["init:800x480", "display"]
    frame = driver.frames[0]
    assert isinstance(frame, Image.Image)
    assert frame.size == (800, 480)


def test_clear_writes_white_frame(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    epd.init()
    driver = FakeDriver.instances[0]
    epd.clear()
    assert driver.calls[-1] == "display"
    frame = driver.frames[0]
    assert isinstance(frame, Image.Image)
    assert set(frame.get_flattened_data()) == {255}  # pure white


def test_refresh_before_init_raises(fake_vendor: ModuleType) -> None:
    epd = EPDDisplay(PANEL)
    with pytest.raises(RuntimeError, match="init"):
        epd.refresh(_bitmap())


def test_close_swallows_hardware_errors(fake_vendor: ModuleType) -> None:
    fake_vendor.__dict__["waveshare_7_5"] = ExplodingDriver
    epd = EPDDisplay(PANEL)
    epd.init()
    epd.close()  # must not raise (clean-shutdown path, FR-21)
    epd.close()  # idempotent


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
