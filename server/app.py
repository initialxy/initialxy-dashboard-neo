"""FastAPI app (A-4, TODO 5.1): LAN API + board page + PWA static mount.

Routes per ARCH §5. Errors are `{ "error": … }` JSON; writes are validated
by pydantic at runtime (the other half of the typed contract). Capacity is
enforced in the editor only — the server persists what it's sent and the
board slices (FR-3/FR-10).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.types import Scope

from server.config import Config
from server.display import Display
from server.market.provider import StockSnapshot
from server.market.service import MarketService
from server.models import DashboardDoc, SearchHit, Settings, Stock, StockQuote, Task
from server.render.board import board_html
from server.render.renderer import Renderer
from server.sched import Scheduler
from server.store import Store

_log = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[1]


class ErrorBody(TypedDict):
    """The one error shape every route can emit (ARCH §5.1) — declared in
    the schema so generated clients get typed error branches.
    TypedDict (not pydantic) keeps mypy --strict's explicit-any rule quiet
    at the pydantic plugin boundary."""

    error: str


_ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    422: {"model": ErrorBody},
    500: {"model": ErrorBody},
}


class _SPAStaticFiles(StaticFiles):
    """Static files with an SPA fallback: deep links (e.g. /task/new) serve
    the editor's index.html instead of 404."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            # Starlette raises instead of returning the 404 — SPA deep links
            # fall back to index.html and let the client router take it here.
            if exc.status_code != 404:
                raise
            return await super().get_response("index.html", scope)


@dataclass
class Service:
    """Everything the routes need; assembled once in `server.main`."""

    config: Config
    store: Store
    market: MarketService
    renderer: Renderer
    display: Display
    scheduler: Scheduler | None = None


def create_app(svc: Service) -> FastAPI:
    app = FastAPI(title="initialxy-dashboard-neo", version="1.0", docs_url=None, redoc_url=None)

    def _now() -> datetime:
        return datetime.now(svc.config.dashboard_time_zone)

    def _board_html() -> str:
        doc = svc.store.get_doc()
        symbols = [s.symbol for s in doc.stocks]
        snapshots = svc.market.get_snapshot(symbols, doc.settings.chart_period)
        return board_html(doc, snapshots, _now(), svc.config)

    # ---- errors: { "error": … } (ARCH §5.1) ----

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": exc.errors()[0]["msg"]})

    @app.exception_handler(Exception)
    async def _server_error(request: Request, exc: Exception) -> JSONResponse:
        _log.exception("unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"error": "internal server error"})

    # ---- document API ----

    @app.get("/api/dashboard", response_model=DashboardDoc, responses=_ERROR_RESPONSES)
    def get_dashboard() -> DashboardDoc:
        return svc.store.get_doc()

    @app.get("/api/quotes", response_model=list[StockQuote], responses=_ERROR_RESPONSES)
    def get_quotes() -> list[StockQuote]:
        """Editor stock rows (mock screen 1): price + change + sparkline history
        at the settings chart period. Shares the market service's fetch
        discipline with the scheduler — the same symbol/period key means no
        extra provider call."""
        doc = svc.store.get_doc()
        period = doc.settings.chart_period
        snapshots: dict[str, StockSnapshot] = {}
        symbols = [s.symbol for s in doc.stocks]
        if symbols:
            snapshots = svc.market.get_snapshot(symbols, period)
        return [
            StockQuote(
                symbol=sym,
                price=snap.price if snap is not None else None,
                change_percent=snap.change_percent(period) if snap is not None else None,
                history=list(snap.history) if snap is not None else [],
            )
            for sym, snap in ((sym, snapshots.get(sym)) for sym in symbols)
        ]

    @app.put("/api/stocks", response_model=DashboardDoc, responses=_ERROR_RESPONSES)
    def put_stocks(stocks: list[Stock]) -> DashboardDoc:
        svc.store.put_stocks(stocks)
        return svc.store.get_doc()

    @app.put("/api/tasks", response_model=DashboardDoc, responses=_ERROR_RESPONSES)
    def put_tasks(tasks: list[Task]) -> DashboardDoc:
        svc.store.put_tasks(tasks)
        return svc.store.get_doc()

    @app.put("/api/settings", response_model=DashboardDoc, responses=_ERROR_RESPONSES)
    def put_settings(settings: Settings) -> DashboardDoc:
        svc.store.put_settings(settings)
        return svc.store.get_doc()

    @app.post("/api/reprint", status_code=202, responses=_ERROR_RESPONSES)
    def reprint() -> dict[str, str]:
        if svc.scheduler is not None:
            svc.scheduler.request_reprint()
        return {"status": "scheduled"}

    @app.get("/api/market/search", response_model=list[SearchHit], responses=_ERROR_RESPONSES)
    def market_search(q: str) -> list[SearchHit]:
        return svc.market.search(q)

    # ---- board page (zero-JS) ----

    @app.get("/board", response_class=Response)
    def board() -> Response:
        return Response(content=_board_html(), media_type="text/html")

    # ---- editor PWA ----

    dist = REPO / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", _SPAStaticFiles(directory=dist, html=True), name="pwa")

    return app
