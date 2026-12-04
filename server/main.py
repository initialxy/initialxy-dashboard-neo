"""Entry point — one asyncio process: web service + scheduler + pipeline (ARCH §0).

`python -m server.main --no-display` runs the full pipeline headless:
config → store → market (StaticProvider) → board HTML → WeasyPrint → 1-bit
PNG on disk. Without the flag it serves the LAN API + scheduler on the real
display (or PNG output with `--no-display` + `--once`).
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from server.config import Config, load_config
from server.display import Display, EPDDisplay, NoDisplay
from server.market.provider import MarketProvider
from server.market.service import MarketService
from server.render.board import TEMPLATE_DIR, board_html
from server.render.renderer import Renderer, WeasyPrintRenderer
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


def build_pipeline(
    config_path: Path,
    db_path: Path,
    *,
    no_display: bool,
    png_path: Path,
    provider: MarketProvider | None = None,
) -> Pipeline:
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
    return Pipeline(config=config, store=store, market=market, renderer=renderer, display=display)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="server.main", description="initialxy-dashboard-neo")
    parser.add_argument("--config", type=Path, default=REPO / "config.json")
    parser.add_argument("--db", type=Path, default=REPO / "data" / "dashboard.db")
    parser.add_argument(
        "--no-display",
        action="store_true",
        help="swap the e-paper for a PNG writer (dev/CI headless pipeline)",
    )
    parser.add_argument("--png", type=Path, default=REPO / "data" / "board.png")
    parser.add_argument(
        "--once",
        action="store_true",
        help="with --no-display: render one board and exit (default behaviour)",
    )
    parser.add_argument("--static", action="store_true", help="use the StaticProvider fixtures")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    provider: MarketProvider | None = None
    if args.static:
        from server.market.static import StaticProvider

        provider = StaticProvider()

    pipeline = build_pipeline(
        args.config, args.db, no_display=args.no_display, png_path=args.png, provider=provider
    )
    pipeline.display.init()
    pipeline.render_board()

    if args.no_display:
        pipeline.store.close()
        return 0

    # TODO(M5): serve the LAN API + scheduler loop (uvicorn).
    print("server mode lands in M5 — use --no-display for now", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
