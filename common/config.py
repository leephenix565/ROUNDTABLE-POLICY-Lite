"""Configuration loading helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_config(path: str | Path) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.is_absolute():
        config_path = REPO_ROOT / config_path
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config must be a mapping: {config_path}")
    return data


def repo_path(*parts: str | Path) -> Path:
    return REPO_ROOT.joinpath(*map(Path, parts))


def configured_path(config: dict[str, Any], key: str, default: str) -> Path:
    paths = config.get("paths", {})
    value = paths.get(key, default) if isinstance(paths, dict) else default
    path = Path(value)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def get_seed(config: dict[str, Any]) -> int:
    return int(config.get("seed", 42))
