"""SVG sparkline builder for board stock cards (A-2, FR-1/FR-15).

Hard rules (ARCH §1.2, spike-validated):
- **presentation attributes only** (`fill=`, `stroke=`, `stroke-dasharray=`) —
  WeasyPrint ignores SVG properties delivered as CSS;
- no CSS classes, no gradients here; the template supplies layout.

Period semantics (FR-15):
- **1D** — dotted prev-close baseline + solid fill between line and baseline;
- **5D/1M** — y-range spans the line's low→high, no baseline, no fill.

Empty history ⇒ the builder returns `None` and the template renders NO DATA
(FR-7).

Intraday partial draw (FR-1): while the session is open the 1D chart only
occupies the leftmost `draw_fraction` of the box — the newest point lands at
`draw_fraction * SPARK_W`, so the ink stops exactly where the header's
session-progress bar stops (as in the original). The prev-close baseline still
spans the full width, like the original's reference line.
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


def _scale(values: list[float], lo: float, hi: float, box_h: float) -> list[float]:
    """Map values linearly into [EDGE, box_h - EDGE] (inverted: high → top)."""
    span = hi - lo
    if span <= 0:
        return [box_h / 2] * len(values)
    usable = box_h - 2 * _EDGE
    return [_EDGE + (hi - v) * usable / span for v in values]


def _fmt(n: float) -> str:
    return f"{n:.1f}".rstrip("0").rstrip(".")


def sparkline_svg(
    snap: StockSnapshot | None,
    period: ChartPeriod,
    draw_fraction: float = 1.0,
    box_h: int = SPARK_H,
) -> str | None:
    """Return the chart SVG markup, or None when there is no data (NO DATA).

    `draw_fraction` (0-1) compresses the x-axis so the newest point lands at
    `draw_fraction * SPARK_W`; 1.0 (default) draws the full box.
    `box_h` is the chart's design-box height — the board passes
    `BoardMetrics.spark_h` so the SVG box can never drift from the layout
    metric (Q2.2); the default keeps standalone callers (tests, fixtures)
    on the settled design box.
    """
    if snap is None or not snap.history:
        return None
    history = list(snap.history)
    fraction = min(max(draw_fraction, 0.0), 1.0)

    if period is ChartPeriod.D1 and snap.prev_close is not None:
        values = [*history, snap.prev_close]
        lo, hi = min(values), max(values)
    else:
        lo, hi = min(history), max(history)

    ys = _scale(history, lo, hi, box_h)
    n = len(history)
    span_w = SPARK_W * fraction
    xs = [i * span_w / (n - 1) for i in range(n)] if n > 1 else [span_w / 2]
    pts = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in zip(xs, ys, strict=True))

    parts = [
        f'<svg viewBox="0 0 {SPARK_W} {box_h}" preserveAspectRatio="none" '
        f'width="100%" height="{box_h}">'
    ]

    if period is ChartPeriod.D1 and snap.prev_close is not None:
        base_y = _scale([snap.prev_close], lo, hi, box_h)[0]
        # Solid fill between the price line and the prev-close baseline.
        fill_d = (
            "M"
            + " L".join(f"{_fmt(x)},{_fmt(y)}" for x, y in zip(xs, ys, strict=True))
            + f" L{_fmt(xs[-1])},{_fmt(base_y)} L{_fmt(xs[0])},{_fmt(base_y)} Z"
        )
        parts.append(f'<path d="{fill_d}" fill="#000" stroke="none"/>')
        parts.append(
            f'<line x1="0" y1="{_fmt(base_y)}" x2="{SPARK_W}" y2="{_fmt(base_y)}" '
            f'stroke="#000" stroke-width="2" stroke-dasharray="1 5"/>'
        )

    parts.append(f'<polyline points="{pts}" fill="none" stroke="#000" stroke-width="2"/>')
    parts.append("</svg>")
    return "".join(parts)
