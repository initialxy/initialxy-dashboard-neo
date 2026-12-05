"""Entry-point tests (Q5.2): `Pipeline.render_board` failure isolation and
`main()`'s argument plumbing (--once exit path, --static provider wiring) —
the last big unexercised corner (server.main was at 0 % coverage)."""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

import server.main as main_mod
from server.app import Service
from server.config import load_config
from server.controller import BoardController
from server.market.provider import MarketProvider
from server.market.service import MarketService
from server.market.static import StaticProvider
from server.render.bits import Bitmap
from server.store import Store

REPO = Path(__file__).resolve().parents[2]


class _FakeRenderer:
    """Renderer stub: returns a greyscale panel bitmap, or explodes."""

    def __init__(self, boom: bool = False) -> None:
        self._boom = boom
        self.calls: list[tuple[str, int, int]] = []

    def render(self, html: str, width: int, height: int) -> Bitmap:
        if self._boom:
            raise RuntimeError("renderer down")
        self.calls.append((html, width, height))
        return Image.new("L", (width, height))


class _FakeDisplay:
    """Display stub: records init/refresh/clear/close."""

    def __init__(self, boom_refresh: bool = False) -> None:
        self._boom_refresh = boom_refresh
        self.calls: list[str] = []
        self.refreshed: list[Bitmap] = []

    def init(self) -> None:
        self.calls.append("init")

    def refresh(self, bitmap: Bitmap) -> None:
        if self._boom_refresh:
            raise RuntimeError("panel down")
        self.calls.append("refresh")
        self.refreshed.append(bitmap)

    def clear(self) -> None:
        self.calls.append("clear")

    def close(self) -> None:
        self.calls.append("close")


def _pipeline(tmp_path: Path, renderer: _FakeRenderer, display: _FakeDisplay) -> main_mod.Pipeline:
    config = load_config(REPO / "config.json")
    store = Store(tmp_path / "pipeline.db")

    def clock() -> datetime:
        return datetime.now(config.dashboard_time_zone)

    market = MarketService(StaticProvider(), config.market, clock)
    controller = BoardController(config=config, store=store, market=market, clock=clock)
    return main_mod.Pipeline(controller=controller, renderer=renderer, display=display, clock=clock)


# ---- Pipeline.render_board: failure isolation (FR-21) ------------------------


def test_render_board_refreshes_display(tmp_path: Path) -> None:
    renderer = _FakeRenderer()
    display = _FakeDisplay()
    _pipeline(tmp_path, renderer, display).render_board()
    assert display.calls == ["refresh"]
    assert len(renderer.calls) == 1
    _html, width, height = renderer.calls[0]
    config = load_config(REPO / "config.json")
    assert (width, height) == (config.panel.width, config.panel.height)


def test_render_board_swallows_renderer_failure(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    renderer = _FakeRenderer(boom=True)
    display = _FakeDisplay()
    with caplog.at_level(logging.ERROR, logger="server.main"):
        _pipeline(tmp_path, renderer, display).render_board()  # must not raise
    assert display.calls == []
    assert "board render failed" in caplog.text


def test_render_board_swallows_display_failure(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    renderer = _FakeRenderer()
    display = _FakeDisplay(boom_refresh=True)
    with caplog.at_level(logging.ERROR, logger="server.main"):
        _pipeline(tmp_path, renderer, display).render_board()  # must not raise
    assert "board render failed" in caplog.text


def test_pipeline_close_closes_display_and_store(tmp_path: Path) -> None:
    renderer = _FakeRenderer()
    display = _FakeDisplay()
    pipeline = _pipeline(tmp_path, renderer, display)
    pipeline.close()
    assert display.calls == ["close"]
    # the store connection is really gone: a later read fails
    with pytest.raises(sqlite3.ProgrammingError):
        pipeline.controller.store.get_doc()


# ---- main(): argument plumbing ----------------------------------------------


class _RecordingPipeline:
    """Pipeline stub for the plumbing tests: records the lifecycle calls."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.display = _FakeDisplay()

    def render_board(self) -> None:
        self.calls.append("render")

    def close(self) -> None:
        self.calls.append("close")


def _service(tmp_path: Path) -> Service:
    config = load_config(REPO / "config.json")
    store = Store(tmp_path / "svc.db")

    def clock() -> datetime:
        return datetime.now(config.dashboard_time_zone)

    market = MarketService(StaticProvider(), config.market, clock)
    return Service(
        store=store,
        market=market,
        controller=BoardController(config=config, store=store, market=market, clock=clock),
    )


@pytest.fixture
def build_capture(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[dict[str, object], _RecordingPipeline]:
    """Replace `build_services` with a recorder; yields the captured kwargs
    and the recording pipeline (filled once main() calls in)."""
    captured: dict[str, object] = {}
    pipeline = _RecordingPipeline()

    def fake_build(
        config_path: Path,
        db_path: Path,
        *,
        no_display: bool,
        png_path: Path,
        provider: MarketProvider | None = None,
    ) -> tuple[Service, _RecordingPipeline]:
        captured["config_path"] = config_path
        captured["db_path"] = db_path
        captured["no_display"] = no_display
        captured["png_path"] = png_path
        captured["provider"] = provider
        return _service(tmp_path), pipeline

    monkeypatch.setattr(main_mod, "build_services", fake_build)
    return captured, pipeline


def test_once_path_renders_closes_and_exits(
    build_capture: tuple[dict[str, object], _RecordingPipeline],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_serve(*args: object, **kwargs: object) -> int:
        raise AssertionError("--once must not start the server")

    monkeypatch.setattr(main_mod, "_serve", no_serve)

    db = tmp_path / "main.db"
    png = tmp_path / "board.png"
    code = main_mod.main(
        [
            "--config",
            str(REPO / "config.json"),
            "--db",
            str(db),
            "--no-display",
            "--png",
            str(png),
            "--static",
            "--once",
        ]
    )
    assert code == 0
    captured, pipeline = build_capture
    assert pipeline.display.calls == ["init"]
    assert pipeline.calls == ["render", "close"]
    assert isinstance(captured["provider"], StaticProvider)
    assert captured["no_display"] is True
    assert captured["config_path"] == REPO / "config.json"
    assert captured["db_path"] == db
    assert captured["png_path"] == png


def test_static_flag_wires_static_provider(
    build_capture: tuple[dict[str, object], _RecordingPipeline],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    served: list[_RecordingPipeline] = []

    async def fake_serve(service: Service, pipeline: _RecordingPipeline) -> int:
        served.append(pipeline)
        return 0

    monkeypatch.setattr(main_mod, "_serve", fake_serve)

    code = main_mod.main(
        ["--config", str(REPO / "config.json"), "--db", str(tmp_path / "m.db"), "--static"]
    )
    assert code == 0
    captured, _ = build_capture
    assert isinstance(captured["provider"], StaticProvider)
    assert served  # the server path ran


def test_without_static_flag_provider_is_none(
    build_capture: tuple[dict[str, object], _RecordingPipeline],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_serve(service: Service, pipeline: _RecordingPipeline) -> int:
        return 0

    monkeypatch.setattr(main_mod, "_serve", fake_serve)

    code = main_mod.main(["--config", str(REPO / "config.json"), "--db", str(tmp_path / "m.db")])
    assert code == 0
    captured, _ = build_capture
    assert captured["provider"] is None
