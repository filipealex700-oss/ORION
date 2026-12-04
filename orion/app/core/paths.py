"""Gerenciamento de paths do ORION."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

ORION_HOME = os.environ.get("ORION_HOME", "")
XDG_DATA_HOME = os.environ.get("XDG_DATA_HOME", "")
XDG_CONFIG_HOME = os.environ.get("XDG_CONFIG_HOME", "")


def get_project_root() -> Path:
    if ORION_HOME:
        return Path(ORION_HOME)
    
    current = Path(__file__).resolve().parent
    for parent in [current] + list(current.parents):
        if (parent / "config.json").exists() or (parent / "nucleo.py").exists():
            return parent
    return current.parent


def get_data_dir() -> Path:
    if XDG_DATA_HOME:
        return Path(XDG_DATA_HOME) / "orion"
    if ORION_HOME:
        return Path(ORION_HOME) / "data"
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            return Path(local_app_data) / "ORION"
    return Path.home() / ".local" / "share" / "orion"


def get_config_dir() -> Path:
    if XDG_CONFIG_HOME:
        return Path(XDG_CONFIG_HOME) / "orion"
    if ORION_HOME:
        return Path(ORION_HOME) / "config"
    if sys.platform == "win32":
        app_data = os.environ.get("APPDATA", "")
        if app_data:
            return Path(app_data) / "ORION"
    return Path.home() / ".config" / "orion"


def get_cache_dir() -> Path:
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            return Path(local_app_data) / "ORION" / "cache"
    return Path.home() / ".cache" / "orion"


def get_log_dir() -> Path:
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            return Path(local_app_data) / "ORION" / "logs"
    return Path.home() / ".local" / "share" / "orion" / "logs"


def get_config_path() -> Path:
    return get_config_dir() / "config.toml"


def get_legacy_config_path() -> Path:
    return get_project_root() / "config.json"


def ensure_dirs() -> None:
    dirs = [get_data_dir(), get_config_dir(), get_cache_dir(), get_log_dir()]
    for dir_path in dirs:
        dir_path.mkdir(parents=True, exist_ok=True)


class ConfigurationError(Exception):
    pass


__all__ = [
    "ConfigurationError",
    "ensure_dirs",
    "get_cache_dir",
    "get_config_dir",
    "get_config_path",
    "get_data_dir",
    "get_legacy_config_path",
    "get_log_dir",
    "get_project_root",
]
