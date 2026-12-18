"""Frozen asset path resolution for AquaDiff-Bench v1.1."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REGISTRY_FINGERPRINT = "ffbc8b45278774e9317b8c53780753fd3a180f351dff7defed77d1bb4ce63ad6"


def get_repo_root() -> Path:
    """Return the repository root (or PyInstaller bundle root) containing `assets/`."""
    env_assets = os.environ.get("AQUADIFF_ASSETS_DIR")
    if env_assets:
        return Path(env_assets).resolve().parent
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass).resolve()
    return Path(__file__).resolve().parent.parent


def get_assets_dir() -> Path:
    """Return the directory storing frozen database, solubility, and ML registry assets."""
    env_assets = os.environ.get("AQUADIFF_ASSETS_DIR")
    if env_assets:
        return Path(env_assets).resolve()
    return get_repo_root() / "assets"


def get_db_path() -> Path:
    """Return path to the frozen DuckDB experimental database."""
    if os.environ.get("AQUADIFF_DB_PATH"):
        return Path(os.environ["AQUADIFF_DB_PATH"]).resolve()
    return get_assets_dir() / "db" / "experimental_records.duckdb"


def get_solubility_path() -> Path:
    """Return path to the frozen CRC equilibrium solubility table."""
    if os.environ.get("AQUADIFF_SAT_PATH"):
        return Path(os.environ["AQUADIFF_SAT_PATH"]).resolve()
    return get_assets_dir() / "solubility" / "solubility_frozen.json"


def get_registry_dir() -> Path:
    """Return path to the frozen ML numerical backend registry directory."""
    if os.environ.get("AQUADIFF_REGISTRY_DIR"):
        return Path(os.environ["AQUADIFF_REGISTRY_DIR"]).resolve()
    return get_assets_dir() / "registry" / REGISTRY_FINGERPRINT
