#!/usr/bin/env python3
"""Dump the FastAPI OpenAPI schema to stdout — the contract source for codegen.

Builds the real app with schema-only stand-ins (temp SQLite store,
StaticProvider) so `openapi-typescript` generates the editor's TypeScript
types from the server's actual routes (ARCH §5.1, TODO 5.3). Routes never
touch the renderer or the display, so no stand-ins for those are needed.
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


from server.app import Service, create_app  # noqa: E402
from server.config import load_config  # noqa: E402
from server.controller import BoardController  # noqa: E402
from server.market.service import MarketService  # noqa: E402
from server.market.static import StaticProvider  # noqa: E402
from server.store import Store  # noqa: E402


def main() -> int:
    config = load_config(REPO / "config.json")
    with tempfile.TemporaryDirectory(prefix="dash-openapi-") as tmp:
        root = Path(tmp)
        store = Store(root / "schema.db")
        try:
            clock = lambda: datetime.now(config.dashboard_time_zone)  # noqa: E731
            market = MarketService(StaticProvider(), config.market, clock)
            svc = Service(
                store=store,
                market=market,
                controller=BoardController(config=config, store=store, market=market, clock=clock),
            )
            print(json.dumps(create_app(svc).openapi(), indent=2))
        finally:
            store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
