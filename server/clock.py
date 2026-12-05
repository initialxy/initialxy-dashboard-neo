"""The one clock seam: every time-dependent component receives a `Clock`.

Time is a cross-cutting concern, so it gets exactly one injection pattern —
a zero-arg callable returning an aware `datetime` (Q7.2). Components never
call `datetime.now()` themselves; the composition root (`server.main`) builds
the one real clock and threads it through. Consumers convert with
`astimezone` as needed, so the clock's own time zone is irrelevant.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

__all__ = ["Clock"]

Clock = Callable[[], datetime]
