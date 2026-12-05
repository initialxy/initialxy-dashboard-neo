"""Entry point — one asyncio process: web service + scheduler + pipeline (ARCH §0).

- `python -m server.main --once` — headless one-shot pipeline:
  config → store → market → board HTML → WeasyPrint → 1-bit PNG (dev/CI).
- `python -m server.main` — serves the LAN API (A-4) and runs the 60 s
  reprint scheduler against the e-paper (A-1). SIGTERM clears the panel
  to white (FR-21 clean shutdown).
- `--no-display` composes with either: swaps the e-paper for a PNG writer,
  so the full server can be exercised on a dev machine without hardware.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from server.app import Service, create_app
from server.clock import Clock
from server.config import load_config
from server.controller import BoardController
from server.display import Display, EPDDisplay, NoDisplay
from server.market.provider import MarketProvider
from server.market.service import MarketService
from server.render.board import TEMPLATE_DIR
from server.render.renderer import Renderer, WeasyPrintRenderer
from server.sched import Scheduler
from server.store import Store

REPO = Path(__file__).resolve().parents[1]

_log = logging.getLogger(__name__)


@dataclass
class Pipeline:
    """The steady-state chain: controller (doc → market → HTML) → bitmap → display.

    The data half lives in `BoardController` (shared with the web routes);
    the pipeline adds rendering and the panel, and owns teardown.
    """

    controller: BoardController
    renderer: Renderer
    display: Display
    clock: Clock

    def render_board(self) -> None:
        """One full cycle. Any failure keeps the last image (FR-21)."""
        try:
            html = self.controller.board_html()
            panel = self.controller.config.panel
            bitmap = self.renderer.render(html, panel.width, panel.height)
            self.display.refresh(bitmap)
        except Exception:
            _log.exception("board render failed — keeping last image")

    def close(self) -> None:
        self.display.close()
        self.controller.store.close()


def build_services(
    config_path: Path,
    db_path: Path,
    *,
    no_display: bool,
    png_path: Path,
    provider: MarketProvider | None = None,
) -> tuple[Service, Pipeline]:
    config = load_config(config_path)
    store = Store(db_path)
    if provider is None:
        from server.market.yfinance_provider import YFinanceProvider

        provider = YFinanceProvider()

    # The one clock seam: every time-dependent component receives this (Q7.2).
    def clock() -> datetime:
        return datetime.now(config.dashboard_time_zone)

    market = MarketService(provider, config.market, clock)
    controller = BoardController(config=config, store=store, market=market, clock=clock)
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    display: Display = NoDisplay(png_path) if no_display else EPDDisplay(config.panel)
    pipeline = Pipeline(controller=controller, renderer=renderer, display=display, clock=clock)
    service = Service(store=store, market=market, controller=controller)
    return service, pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="server.main", description="initialxy-dashboard-neo")
    parser.add_argument("--config", type=Path, default=REPO / "config.json")
    parser.add_argument("--db", type=Path, default=REPO / "data" / "dashboard.db")
    parser.add_argument(
        "--no-display", action="store_true", help="swap the e-paper for a PNG writer (dev box)"
    )
    parser.add_argument("--png", type=Path, default=REPO / "data" / "board.png")
    parser.add_argument("--once", action="store_true", help="render one board and exit")
    parser.add_argument("--static", action="store_true", help="use the StaticProvider fixtures")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    provider: MarketProvider | None = None
    if args.static:
        from server.market.static import StaticProvider

        provider = StaticProvider()

    service, pipeline = build_services(
        args.config, args.db, no_display=args.no_display, png_path=args.png, provider=provider
    )
    pipeline.display.init()

    if args.once:
        pipeline.render_board()
        pipeline.close()
        return 0

    return asyncio.run(_serve(service, pipeline))


async def _serve(service: Service, pipeline: Pipeline) -> int:
    import uvicorn

    scheduler = Scheduler(pipeline.render_board, pipeline.clock)
    service.scheduler = scheduler

    app = create_app(service)
    uv_config = uvicorn.Config(
        app, host="0.0.0.0", port=pipeline.controller.config.port, log_level="info"
    )
    server = uvicorn.Server(uv_config)

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    def _terminate(signum: int, _frame: object) -> None:
        _log.info("signal %d — shutting down", signum)
        scheduler.stop()
        server.should_exit = True
        stop.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _terminate, sig, None)

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        await server.serve()
        await scheduler_task
    finally:
        # FR-21: clean shutdown clears the panel to white; power loss keeps
        # the last image (e-ink retains).
        try:
            pipeline.display.clear()
        except Exception:
            _log.warning("panel clear failed", exc_info=True)
        pipeline.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
