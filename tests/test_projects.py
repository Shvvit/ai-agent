from __future__ import annotations

import pytest

from business.projects import ProjectStore


def test_project_create_and_list_use_isolated_workspace(tmp_path):
    store = ProjectStore(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    project = store.create("Strona restauracji", "Witryna i menu")
    assert project["name"] == "Strona restauracji"
    assert project["workspace_path"] == f"projects/{project['id']}"
    folder = tmp_path / "workspace" / project["workspace_path"]
    assert folder.is_dir()
    if __import__("os").name == "posix":
        assert folder.stat().st_mode & 0o777 == 0o700
    assert store.list_projects() == [project]


@pytest.mark.parametrize("name", ["", " " * 2, "x" * 121, "bad" + chr(0)])
def test_project_rejects_invalid_names(tmp_path, name):
    store = ProjectStore(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    with pytest.raises(ValueError):
        store.create(name)


def test_project_rejects_invalid_descriptions_and_limits(tmp_path):
    store = ProjectStore(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    with pytest.raises(ValueError):
        store.create("Valid", "x" * 2001)
    for limit in (0, 501, True, "20"):
        with pytest.raises(ValueError):
            store.list_projects(limit)


def test_project_creation_rejects_symlinked_projects_root(tmp_path):
    store = ProjectStore(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (tmp_path / "workspace" / "projects").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation is unavailable on this host.")
    with pytest.raises(PermissionError):
        store.create("Should not escape")
    assert list(outside.iterdir()) == []
