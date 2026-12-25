from __future__ import annotations

import os
import sys

import pytest

from core.paths import get_data_dir, get_db_path, get_order_db_path, get_workspace_dir


def test_data_and_workspace_paths_are_stable_and_configurable(tmp_path, monkeypatch):
    data = tmp_path / "astra-data"
    workspace = tmp_path / "astra-work"
    monkeypatch.setenv("ASTRA_DATA_DIR", str(data))
    monkeypatch.setenv("ASTRA_WORKSPACE_DIR", str(workspace))
    assert get_data_dir() == data.resolve()
    assert get_workspace_dir() == workspace.resolve()
    assert data.is_dir() and workspace.is_dir()


def test_order_database_path_is_shared_and_override_is_absolute(tmp_path, monkeypatch):
    data = tmp_path / "shared"
    monkeypatch.setenv("ASTRA_DATA_DIR", str(data))
    monkeypatch.delenv("ASTRA_ORDER_DB", raising=False)
    assert get_order_db_path() == (data / "orders.db").resolve()
    custom = tmp_path / "custom-orders.db"
    monkeypatch.setenv("ASTRA_ORDER_DB", str(custom))
    assert get_order_db_path() == custom.resolve()


def test_database_names_cannot_escape_data_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("ASTRA_DATA_DIR", str(tmp_path / "data"))
    for name in ("../escape.db", "nested/file.db", "", ".."):
        with pytest.raises(ValueError):
            get_db_path(name)



def test_relative_environment_paths_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("ASTRA_DATA_DIR", "relative-data")
    with pytest.raises(ValueError):
        get_data_dir()
    monkeypatch.setenv("ASTRA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ASTRA_WORKSPACE_DIR", "relative-workspace")
    with pytest.raises(ValueError):
        get_workspace_dir()
    monkeypatch.setenv("ASTRA_WORKSPACE_DIR", str(tmp_path / "workspace"))
    monkeypatch.setenv("ASTRA_ORDER_DB", "relative-orders.db")
    with pytest.raises(ValueError):
        get_order_db_path()



def test_relative_xdg_data_home_is_rejected(tmp_path, monkeypatch):
    if os.name == "nt" or sys.platform == "darwin":
        pytest.skip("XDG_DATA_HOME is used only on Linux/Unix.")
    monkeypatch.delenv("ASTRA_DATA_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", "relative-xdg")
    with pytest.raises(ValueError):
        get_data_dir()
