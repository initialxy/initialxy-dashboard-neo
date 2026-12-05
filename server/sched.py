"""Reprint scheduler (TODO 5.2): startup print + 60 s wall-clock-aligned cycle + push trigger.

The steady state is `schedule → market → board → renderer → display` every
60 s, phase-locked to the wall clock: each tick lands 1 s past a minute
change (FR-6/FR-19 — the phase comes from the clock, not from process
start; the original project offset its phase by 10 s to let its browser
renderer settle, we render with WeasyPrint and need no such slack).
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

from server.clock import Clock

_log = logging.getLogger(__name__)

RenderStep = Callable[[], None]
TickFn = Callable[[datetime], datetime]

# Phase offset past the minute change (see module docstring).
_TICK_PHASE_SECONDS = 1


def next_tick(now: datetime) -> datetime:
    """Next wall-clock tick after `now`: minute boundary + 1 s phase."""
    return (now + timedelta(minutes=1)).replace(second=_TICK_PHASE_SECONDS, microsecond=0)


class Scheduler:
    """Owns the reprint loop. `render_step` is the whole pipeline cycle.

    Time arrives injected (the `Clock` seam + a `tick` function) so tests
    drive cadence with a fake clock and a compressed tick — no monkeypatching.
    """

    def __init__(self, render_step: RenderStep, clock: Clock, tick: TickFn = next_tick) -> None:
        self._render_step = render_step
        self._clock = clock
        self._tick = tick
        self._reprint = asyncio.Event()
        self._stop = asyncio.Event()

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
            now = self._clock()
            delay = (self._tick(now) - now).total_seconds()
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
