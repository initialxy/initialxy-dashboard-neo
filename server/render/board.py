"""Board composition (A-2): (doc, snapshots, settings, clock) → HTML string.

All server-side computation lives here (FR-1: timezone clock, market readout,
per-period change, task states); the template is pure presentation. Named
metrics on the 8 px grid are the FR-23 re-composition path — the template reads
every dimension from `BoardMetrics`, no magic numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from server.config import Config
from server.market.provider import StockSnapshot
from server.models import ChartPeriod, DashboardDoc, Settings
from server.render.charts import sparkline_svg

__all__ = ["BoardMetrics", "board_html"]

TEMPLATE_DIR = Path(__file__).parent / "template"

MAX_STOCKS = 4  # board capacity (FR-3)
MAX_TASKS = 6
TASK_TITLE_CHARS = 46  # server-side clamp ≈ 2 lines (no -webkit-line-clamp)

_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "j2", "xml"]),
)


@dataclass(frozen=True)
class BoardMetrics:
    """The mockup's `:root` custom properties, as named metrics (FR-23).

    Defaults are the settled 800x480 composition; another panel is a
    re-composition from the same tokens, not a rewrite.
    """

    stage_w: int = 800
    stage_h: int = 480
    header_h: int = 72
    w_date: int = 150
    w_mkt: int = 290
    w_col_stock: int = 484
    w_col_task: int = 314
    w_tk: int = 62
    w_px: int = 96
    seclabel_h: int = 36
    row_stock: int = 93
    topline_h: int = 23
    spark_h: int = 55
    row_task: int = 62
    bar_h: int = 10
    edge: int = 20
    edge_time: int = 24
    edge_task: int = 16
    rule: int = 2
    gap: int = 8
    gap_in: int = 6
    stripe_ink: int = 4
    stripe_paper: int = 8
    t_label: int = 12
    t_text: int = 14
    t_head: int = 15
    t_ticker: int = 17
    t_price: int = 19
    t_clock: int = 42

    @classmethod
    def for_panel(cls, width: int, height: int) -> BoardMetrics:
        """Re-compose for another panel: columns absorb the width change."""
        m = cls(stage_w=width, stage_h=height)
        return cls(**{**m.__dict__, "w_col_stock": width - m.rule - m.w_col_task})


def _tz_label(tz: ZoneInfo | str) -> str:
    """`America/Los_Angeles` → `AMERICA / LOS ANGELES` (FR-1)."""
    key = str(tz)
    parts = [p.strip().upper() for p in key.split("/")]
    return " / ".join(parts)


def _clock_str(now: datetime, clock_format: str) -> str:
    if clock_format == "12h":
        return now.strftime("%I:%M %p").lstrip("0")
    return now.strftime("%H:%M")


def _market_readout(now: datetime, config: Config) -> tuple[bool, str, float]:
    """(session open?, label, progress 0-1) computed in market time (FR-1/FR-17)."""
    local = now.astimezone(config.market.time_zone)
    if local.weekday() >= 5:
        return False, "MARKET CLOSED", 0.0
    hhmm = local.strftime("%H:%M")
    if hhmm < config.market.open or hhmm >= config.market.close:
        return False, "MARKET CLOSED", 0.0
    open_h, open_m = (int(x) for x in config.market.open.split(":"))
    close_h, close_m = (int(x) for x in config.market.close.split(":"))
    open_dt = local.replace(hour=open_h, minute=open_m, second=0, microsecond=0)
    close_dt = local.replace(hour=close_h, minute=close_m, second=0, microsecond=0)
    elapsed = local - open_dt
    total = close_dt - open_dt
    progress = min(max(elapsed / total, 0.0), 1.0)
    remaining = close_dt - local
    hours, rem = divmod(int(remaining.total_seconds()), 3600)
    minutes = rem // 60
    return True, f"{hours}:{minutes:02d} UNTIL MARKET CLOSE", progress


def _change_str(snap: StockSnapshot | None, period: ChartPeriod) -> str:
    if snap is None:
        return ""
    change = snap.change(period)
    if change is None:
        return ""
    base = snap.prev_close if period is ChartPeriod.D1 and snap.prev_close else snap.history[0]
    if base == 0:
        return ""
    pct = change / base * 100
    glyph = "▼" if change < 0 else "▲"
    return f"{glyph} {abs(pct):.2f}%"


def _clamp_title(title: str) -> str:
    if len(title) <= TASK_TITLE_CHARS:
        return title
    cut = title[:TASK_TITLE_CHARS].rsplit(" ", 1)[0]
    return cut.rstrip(",.;:") + "…"


def _due_str(due: str | None, today: date) -> tuple[str, str]:
    """(chip text, row state) — overdue inverts the row, today the chip (FR-1)."""
    if due is None:
        return "—", ""
    due_date = date.fromisoformat(due)
    if due_date < today:
        return due_date.strftime("%b %d").upper(), "overdue"
    if due_date == today:
        return due_date.strftime("%b %d").upper(), "today"
    return due_date.strftime("%b %d").upper(), ""


def board_html(
    doc: DashboardDoc,
    snapshots: dict[str, StockSnapshot],
    now: datetime,
    config: Config,
    settings: Settings | None = None,
    metrics: BoardMetrics | None = None,
) -> str:
    settings = settings or doc.settings
    metrics = metrics or BoardMetrics.for_panel(config.panel.width, config.panel.height)
    local_now = now.astimezone(config.dashboard_time_zone)

    stocks = []
    for stock in doc.stocks[:MAX_STOCKS]:
        snap = snapshots.get(stock.symbol)
        stocks.append(
            {
                "symbol": stock.symbol,
                "price": f"{snap.price:.2f}" if snap else "—",
                "change": _change_str(snap, settings.chart_period),
                # charts.py emits presentation-attribute SVG (server-side,
                # never user input) — safe to insert unescaped.
                "chart": (
                    None
                    if (svg := sparkline_svg(snap, settings.chart_period)) is None
                    else Markup(svg)
                ),
            }
        )

    tasks = []
    for task in doc.tasks[:MAX_TASKS]:
        due, state = _due_str(task.due, local_now.date())
        tasks.append({"title": _clamp_title(task.title), "due": due, "state": state})
    empty_slots = max(0, MAX_TASKS - len(tasks))

    market_open, until_close, progress = _market_readout(local_now, config)

    template = _env.get_template("board.html.j2")
    return template.render(
        m=metrics,
        date_line=local_now.strftime(config.date_format),
        year_spaced=" ".join(str(local_now.year)),
        clock=_clock_str(local_now, settings.clock_format.value),
        tz_label=_tz_label(config.dashboard_time_zone),
        market_open=market_open,
        until_close=until_close,
        progress_pct=f"{progress * 100:.0f}",
        period_label=settings.chart_period.value,
        task_count_label=f"{len(doc.tasks)} OPEN",
        stocks=stocks,
        tasks=tasks,
        empty_slots=empty_slots,
    )
