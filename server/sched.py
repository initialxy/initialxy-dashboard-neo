"""Reprint scheduler (TODO 5.2): startup print + 60 s wall-clock-aligned cycle + push trigger.

The steady state is `schedule → market → board → renderer → display` every
60 s, aligned to the top of a minute (FR-6/FR-19 — "refresh targets even
minutes": the phase comes from the wall clock, not from process start).
Like the original project, the loop prints once at startup instead of
leaving the panel blank until the first boundary. `POST /api/reprint`
sets the trigger event; the loop wakes early.

Failures are logged and the last image stays on the panel (FR-21): the
render step never raises into the loop. Rendering runs off the event
loop (`asyncio.to_thread` over the renderer's worker pool).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from server.config import Config

_log = logging.getLogger(__name__)

RenderStep = Callable[[], None]


def next_tick(now: datetime) -> datetime:
    """Next wall-clock minute boundary after `now`."""
    return (now + timedelta(minutes=1)).replace(second=0, microsecond=0)


class Scheduler:
    """Owns the reprint loop. `render_step` is the whole pipeline cycle."""

    def __init__(self, render_step: RenderStep, config: Config) -> None:
        self._render_step = render_step
        self._config = config
        self._reprint = asyncio.Event()
        self._stop = asyncio.Event()

    def _now(self) -> datetime:
        return datetime.now(self._config.dashboard_time_zone)

    def request_reprint(self) -> None:
        """Push trigger: wake the loop now instead of at the next tick."""
        self._reprint.set()

    def stop(self) -> None:
        self._stop.set()
        self._reprint.set()

    async def run(self) -> None:
        _log.info("scheduler started (startup print, then 60 s wall-clock aligned)")
        # Startup print: a fresh boot must not leave the panel blank (or on
        # the last image) until the first minute boundary — the original
        # project prints shortly after init for the same reason.
        await self._cycle()
        while not self._stop.is_set():
            delay = (next_tick(self._now()) - self._now()).total_seconds()
            self._reprint.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._reprint.wait(), timeout=max(delay, 0.1))
            if self._stop.is_set():
                break
            await self._cycle()
        _log.info("scheduler stopped")

    async def _cycle(self) -> None:
        try:
            await asyncio.to_thread(self._render_step)
        except Exception:
            _log.exception("reprint cycle failed — keeping last image")
