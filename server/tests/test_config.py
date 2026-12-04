"""Config validation tests (TODO 1.3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from server.config import ConfigError, load_config


def _write(tmp_path: Path, payload: dict[str, object]) -> Path:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_defaults_when_file_missing(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "nope.json")
    assert cfg.port == 8010
    assert str(cfg.dashboard_time_zone) == "America/Los_Angeles"
    assert cfg.date_format == "%a %b %d"
    assert cfg.market.open == "09:30"
    assert cfg.market.close == "16:00"
    assert str(cfg.market.time_zone) == "America/New_York"
    assert (cfg.panel.model, cfg.panel.width, cfg.panel.height) == ("waveshare-7.5", 800, 480)


def test_repo_config_loads() -> None:
    repo_config = Path(__file__).resolve().parents[2] / "config.json"
    cfg = load_config(repo_config)
    assert cfg.panel.width == 800
    assert cfg.panel.height == 480


def test_valid_override(tmp_path: Path) -> None:
    cfg = load_config(
        _write(
            tmp_path,
            {
                "port": 9000,
                "dashboardTimeZone": "Europe/Berlin",
                "panel": {"model": "other", "width": 640, "height": 480},
            },
        )
    )
    assert cfg.port == 9000
    assert str(cfg.dashboard_time_zone) == "Europe/Berlin"
    assert cfg.panel.width == 640
    assert cfg.market.open == "09:30"  # defaults still apply


@pytest.mark.parametrize(
    "payload",
    [
        {"dashboardTimeZone": "Mars/Olympus"},  # invalid IANA
        {"dateFormat": "%a %b %d%"},  # trailing lone '%'
        {"dateFormat": 42},
        {"port": 0},
        {"port": "eighty"},
        {"market": {"open": "25:00"}},
        {"market": {"open": "16:00", "close": "09:30"}},  # open >= close
        {"market": {"timeZone": "Nowhere/Nothing"}},
        {"panel": {"width": 0, "height": 480, "model": "x"}},
        {"panel": "nope"},
    ],
)
def test_invalid_configs_raise(tmp_path: Path, payload: dict[str, object]) -> None:
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, payload))


def test_non_object_config_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text('"not an object"', encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_invalid_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)
