#!/usr/bin/env python3
"""Dump the FastAPI OpenAPI schema to stdout — the contract source for codegen.

Builds the real app with schema-only stand-ins (temp SQLite store, StaticProvider,
a renderer that must never run) so `openapi-typescript` generates the editor's
TypeScript types from the server's actual routes (ARCH §5.1, TODO 5.3).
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
from server.display import NoDisplay  # noqa: E402
from server.market.service import MarketService  # noqa: E402
from server.market.static import StaticProvider  # noqa: E402
from server.render.bits import Bitmap  # noqa: E402
from server.store import Store  # noqa: E402


class SchemaOnlyRenderer:
    """The schema never renders; fail loudly if anything tries."""

    def render(self, html: str, width: int, height: int) -> Bitmap:
        raise AssertionError("renderer must not run during schema dump")


def main() -> int:
    config = load_config(REPO / "config.json")
    with tempfile.TemporaryDirectory(prefix="dash-openapi-") as tmp:
        root = Path(tmp)
        store = Store(root / "schema.db")
        try:
            svc = Service(
                config=config,
                store=store,
                market=MarketService(
                    StaticProvider(),
                    config.market,
                    lambda: datetime.now(config.market.time_zone),
                ),
                renderer=SchemaOnlyRenderer(),
                display=NoDisplay(root / "d.png"),
            )
            print(json.dumps(create_app(svc).openapi(), indent=2))
        finally:
            store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
