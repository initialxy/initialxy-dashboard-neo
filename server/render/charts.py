"""SVG sparkline builder for board stock cards (A-2, FR-1/FR-15).

Hard rules (ARCH §1.2, spike-validated):
- **presentation attributes only** (`fill=`, `stroke=`, `stroke-dasharray=`) —
  WeasyPrint ignores SVG properties delivered as CSS;
- no CSS classes, no gradients here; the template supplies layout.

Period semantics (FR-15):
- **1D** — dotted prev-close baseline + solid fill between line and baseline;
- **7D/30D** — y-range spans the line's low→high, no baseline, no fill.

Empty history ⇒ the builder returns `None` and the template renders NO DATA
(FR-7).
"""

from __future__ import annotations

from server.market.provider import StockSnapshot
from server.models import ChartPeriod

__all__ = ["SPARK_H", "SPARK_W", "sparkline_svg"]

# The chart's design box; the template scales it to the card via
# preserveAspectRatio="none".
SPARK_W = 444
SPARK_H = 55

_EDGE = 1.0  # keep ink 1 px off the box edges, like the mockup


def _scale(values: list[float], lo: float, hi: float) -> list[float]:
    """Map values linearly into [EDGE, SPARK_H - EDGE] (inverted: high → top)."""
    span = hi - lo
    if span <= 0:
        return [SPARK_H / 2] * len(values)
    usable = SPARK_H - 2 * _EDGE
    return [_EDGE + (hi - v) * usable / span for v in values]


def _fmt(n: float) -> str:
    return f"{n:.1f}".rstrip("0").rstrip(".")


def sparkline_svg(snap: StockSnapshot | None, period: ChartPeriod) -> str | None:
    """Return the chart SVG markup, or None when there is no data (NO DATA)."""
    if snap is None or not snap.history:
        return None
    history = list(snap.history)

    if period is ChartPeriod.D1 and snap.prev_close is not None:
        values = [*history, snap.prev_close]
        lo, hi = min(values), max(values)
    else:
        lo, hi = min(history), max(history)

    ys = _scale(history, lo, hi)
    n = len(history)
    xs = [i * SPARK_W / (n - 1) for i in range(n)] if n > 1 else [SPARK_W / 2]
    pts = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in zip(xs, ys, strict=True))

    parts = [
        f'<svg viewBox="0 0 {SPARK_W} {SPARK_H}" preserveAspectRatio="none" '
        f'width="100%" height="{SPARK_H}">'
    ]

    if period is ChartPeriod.D1 and snap.prev_close is not None:
        base_y = _scale([snap.prev_close], lo, hi)[0]
        # Solid fill between the price line and the prev-close baseline.
        fill_d = (
            "M"
            + " L".join(f"{_fmt(x)},{_fmt(y)}" for x, y in zip(xs, ys, strict=True))
            + f" L{_fmt(SPARK_W)},{_fmt(base_y)} L{_fmt(xs[0])},{_fmt(base_y)} Z"
        )
        parts.append(f'<path d="{fill_d}" fill="#000" stroke="none"/>')
        parts.append(
            f'<line x1="0" y1="{_fmt(base_y)}" x2="{SPARK_W}" y2="{_fmt(base_y)}" '
            f'stroke="#000" stroke-width="2" stroke-dasharray="1 5"/>'
        )

    parts.append(f'<polyline points="{pts}" fill="none" stroke="#000" stroke-width="2"/>')
    parts.append("</svg>")
    return "".join(parts)
