from __future__ import annotations

import os
import sys
from pathlib import Path


def get_data_dir() -> Path:
    """Return Astra's per-user persistent data directory, independent of cwd."""
    override = os.environ.get("ASTRA_DATA_DIR", "").strip()
    if override:
        configured = Path(override).expanduser()
        if not configured.is_absolute():
            raise ValueError("ASTRA_DATA_DIR musi być ścieżką absolutną.")
        path = configured.resolve()
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")).expanduser()
        if not base.is_absolute():
            raise ValueError("LOCALAPPDATA musi być ścieżką absolutną.")
        path = base / "AstraAI" / "data"
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "AstraAI" / "data"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")).expanduser()
        if not base.is_absolute():
            raise ValueError("XDG_DATA_HOME musi być ścieżką absolutną.")
        path = base / "astra-ai"
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            path.chmod(0o700)
        except OSError:
            pass
    return path


def get_workspace_dir() -> Path:
    """Return Astra's shared local workspace directory."""
    override = os.environ.get("ASTRA_WORKSPACE_DIR", "").strip()
    configured = Path(override).expanduser() if override else None
    if configured is not None and not configured.is_absolute():
        raise ValueError("ASTRA_WORKSPACE_DIR musi być ścieżką absolutną.")
    path = configured.resolve() if configured is not None else get_data_dir() / "workspace"
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            path.chmod(0o700)
        except OSError:
            pass
    return path


def get_db_path(name: str) -> Path:
    if not isinstance(name, str) or not name or Path(name).name != name or name in {".", ".."}:
        raise ValueError("Nazwa bazy musi być pojedynczą nazwą pliku.")
    return get_data_dir() / name


def get_order_db_path() -> Path:
    """Return the shared order database path used by desktop and local web server."""
    override = os.environ.get("ASTRA_ORDER_DB", "").strip()
    if override:
        configured = Path(override).expanduser()
        if not configured.is_absolute():
            raise ValueError("ASTRA_ORDER_DB musi być ścieżką absolutną.")
        return configured.resolve()
    return get_db_path("orders.db")
