"""config.json load + validation (FR-16 config-file tier, ARCH §6).

Everything here is config-file-only: port, dashboard timezone, date format,
market session parameters and panel geometry. The editor-editable tier lives in
the store (`server/models.py::Settings`).
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = ["Config", "ConfigError", "MarketConfig", "PanelConfig", "load_config"]

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

_DEFAULTS: dict[str, object] = {
    "port": 8010,
    "dashboardTimeZone": "America/Los_Angeles",
    "dateFormat": "%a %b %d",
    "market": {"open": "09:30", "close": "16:00", "timeZone": "America/New_York"},
    "panel": {"model": "waveshare-7.5", "width": 800, "height": 480},
}


class ConfigError(ValueError):
    """Raised with a clear message when config.json is invalid."""


@dataclass(frozen=True)
class MarketConfig:
    open: str  # "HH:MM" in market.timeZone
    close: str
    time_zone: ZoneInfo


@dataclass(frozen=True)
class PanelConfig:
    model: str
    width: int
    height: int


@dataclass(frozen=True)
class Config:
    port: int
    dashboard_time_zone: ZoneInfo
    date_format: str
    market: MarketConfig
    panel: PanelConfig


def _require(mapping: dict[str, object], key: str, where: str) -> object:
    value = mapping.get(key)
    if value is None:
        raise ConfigError(f"config: missing '{key}' in {where}")
    return value


def _zone(value: object, key: str, where: str) -> ZoneInfo:
    if not isinstance(value, str):
        raise ConfigError(f"config: '{key}' in {where} must be a string IANA timezone id")
    try:
        return ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ConfigError(
            f"config: '{key}' in {where} is not a valid IANA timezone: {value!r}"
        ) from exc


def _hhmm(value: object, key: str, where: str) -> str:
    if not isinstance(value, str) or not _HHMM.match(value):
        raise ConfigError(f"config: '{key}' in {where} must be \"HH:MM\" (24 h), got {value!r}")
    return value


def _positive_int(value: object, key: str, where: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"config: '{key}' in {where} must be a positive integer, got {value!r}")
    return value


def load_config(path: Path) -> Config:
    """Load and validate config.json; missing file ⇒ defaults."""
    if not path.exists():
        raw = dict(_DEFAULTS)
    else:
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"config: {path} is not valid JSON: {exc}") from exc
        if not isinstance(loaded, dict):
            raise ConfigError(f"config: {path} must contain a JSON object")
        raw = {**_DEFAULTS, **loaded}

    port_raw = _require(raw, "port", "root")
    if not isinstance(port_raw, int) or isinstance(port_raw, bool) or not (1 <= port_raw <= 65535):
        raise ConfigError(f"config: 'port' must be an integer 1-65535, got {port_raw!r}")

    date_format = _require(raw, "dateFormat", "root")
    if not isinstance(date_format, str):
        raise ConfigError("config: 'dateFormat' must be a strftime pattern string")
    # strftime is lenient about unknown directives; the one reliably broken
    # pattern is a trailing lone '%'. Probe it on a fixed timestamp so the
    # config load fails loudly instead of at render time.
    try:
        time.strftime(date_format, time.gmtime(0))
    except (ValueError, OverflowError) as exc:
        raise ConfigError(
            f"config: 'dateFormat' is not a valid strftime pattern: {date_format!r}"
        ) from exc
    if date_format.endswith("%") and not date_format.endswith("%%"):
        raise ConfigError(f"config: 'dateFormat' ends with a lone '%': {date_format!r}")

    market_raw = _require(raw, "market", "root")
    if not isinstance(market_raw, dict):
        raise ConfigError("config: 'market' must be an object")
    market = MarketConfig(
        open=_hhmm(_require(market_raw, "open", "market"), "open", "market"),
        close=_hhmm(_require(market_raw, "close", "market"), "close", "market"),
        time_zone=_zone(_require(market_raw, "timeZone", "market"), "timeZone", "market"),
    )
    if market.open >= market.close:
        raise ConfigError(
            f"config: market.open must be before market.close ({market.open} >= {market.close})"
        )

    panel_raw = _require(raw, "panel", "root")
    if not isinstance(panel_raw, dict):
        raise ConfigError("config: 'panel' must be an object")
    panel = PanelConfig(
        model=str(_require(panel_raw, "model", "panel")),
        width=_positive_int(_require(panel_raw, "width", "panel"), "width", "panel"),
        height=_positive_int(_require(panel_raw, "height", "panel"), "height", "panel"),
    )

    return Config(
        port=port_raw,
        dashboard_time_zone=_zone(
            _require(raw, "dashboardTimeZone", "root"), "dashboardTimeZone", "root"
        ),
        date_format=date_format,
        market=market,
        panel=panel,
    )
