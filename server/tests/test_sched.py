"""Scheduler tests (TODO 5.2): cadence alignment, push trigger, failure isolation."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from server.clock import Clock
from server.sched import Scheduler, next_tick

LA = ZoneInfo("America/Los_Angeles")


def _clock(start: datetime = datetime(2025, 6, 4, 15, 52, 30, tzinfo=LA)) -> Clock:
    """A frozen fake clock — cadence tests control time, not monkeypatching."""
    now = start

    def clock() -> datetime:
        return now

    return clock


def test_next_tick_is_next_minute_plus_phase() -> None:
    assert next_tick(datetime(2025, 6, 4, 15, 52, 30, 123456, tzinfo=LA)) == datetime(
        2025, 6, 4, 15, 53, 1, tzinfo=LA
    )
    # exactly on a tick → the *next* one (no double tick)
    assert next_tick(datetime(2025, 6, 4, 15, 53, 1, tzinfo=LA)) == datetime(
        2025, 6, 4, 15, 54, 1, tzinfo=LA
    )


def almost_next(now: datetime) -> datetime:
    """Compressed cadence: every tick is ~1 s away instead of up to 60 s."""
    return now.replace(microsecond=0) + timedelta(seconds=1)


async def _wait_until(predicate: Callable[[], bool], timeout: float = 5.0) -> None:
    async def loop() -> None:
        while not predicate():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(loop(), timeout=timeout)


def test_reprint_trigger_wakes_the_loop() -> None:
    cycles: list[float] = []

    def render() -> None:
        cycles.append(time.monotonic())

    sched = Scheduler(render, _clock(), tick=almost_next)

    async def main() -> None:
        task = asyncio.create_task(sched.run())
        await _wait_until(lambda: len(cycles) >= 1)
        before = len(cycles)
        sched.request_reprint()
        # the push must produce a cycle without waiting for the next boundary
        await _wait_until(lambda: len(cycles) > before)
        sched.stop()
        await task

    asyncio.run(main())
    assert len(cycles) >= 2


def test_startup_print_is_immediate() -> None:
    # The boundary is an hour away, yet the startup print must happen at once:
    # a fresh boot must not leave the panel blank until the first tick.
    def far_future(now: datetime) -> datetime:
        return now + timedelta(hours=1)

    cycles: list[float] = []
    sched = Scheduler(lambda: cycles.append(time.monotonic()), _clock(), tick=far_future)

    async def main() -> None:
        task = asyncio.create_task(sched.run())
        await _wait_until(lambda: len(cycles) >= 1, timeout=2.0)
        sched.stop()
        await task

    asyncio.run(main())
    assert len(cycles) == 1


def test_failure_keeps_serving() -> None:
    calls = 0

    def flaky() -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("render exploded")

    sched = Scheduler(flaky, _clock(), tick=almost_next)

    async def main() -> None:
        task = asyncio.create_task(sched.run())
        await _wait_until(lambda: calls >= 2)
        sched.stop()
        await task

    asyncio.run(main())
    assert calls >= 2  # the exception did not kill the loop
