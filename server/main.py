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
from server.config import Config, load_config
from server.display import Display, EPDDisplay, NoDisplay
from server.market.provider import MarketProvider
from server.market.service import MarketService
from server.render.board import TEMPLATE_DIR, board_html
from server.render.renderer import Renderer, WeasyPrintRenderer
from server.sched import Scheduler
from server.store import Store

REPO = Path(__file__).resolve().parents[1]

_log = logging.getLogger(__name__)


@dataclass
class Pipeline:
    """The steady-state chain: store → market → board HTML → bitmap → display."""

    config: Config
    store: Store
    market: MarketService
    renderer: Renderer
    display: Display

    def render_board(self) -> None:
        """One full cycle. Any failure keeps the last image (FR-21)."""
        try:
            doc = self.store.get_doc()
            symbols = [s.symbol for s in doc.stocks]
            snapshots = self.market.get_snapshot(symbols, doc.settings.chart_period)
            now = datetime.now(self.config.dashboard_time_zone)
            html = board_html(doc, snapshots, now, self.config)
            bitmap = self.renderer.render(html, self.config.panel.width, self.config.panel.height)
            self.display.refresh(bitmap)
        except Exception:
            _log.exception("board render failed — keeping last image")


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
    market = MarketService(
        provider,
        config.market,
        lambda: datetime.now(config.market.time_zone),
    )
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    display: Display = NoDisplay(png_path) if no_display else EPDDisplay(config.panel)
    pipeline = Pipeline(
        config=config, store=store, market=market, renderer=renderer, display=display
    )
    service = Service(
        config=config,
        store=store,
        market=market,
        renderer=renderer,
        display=display,
    )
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
        pipeline.store.close()
        return 0

    return asyncio.run(_serve(service, pipeline))


async def _serve(service: Service, pipeline: Pipeline) -> int:
    import uvicorn

    scheduler = Scheduler(pipeline.render_board, service.config)
    service.scheduler = scheduler

    app = create_app(service)
    config = uvicorn.Config(app, host="0.0.0.0", port=service.config.port, log_level="info")
    server = uvicorn.Server(config)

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
        pipeline.display.close()
        pipeline.store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
