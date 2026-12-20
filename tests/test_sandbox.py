from __future__ import annotations

import json
import os
import time

import pytest

from sandbox.errors import SandboxCapacityError, SandboxIntegrityError
from sandbox.manager import SandboxManager
from sandbox.permissions import SandboxPermissions
from sandbox.executor import SandboxExecutor


def test_manager_creates_private_unique_job_directories(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes", max_jobs=2)
    first_id, first = manager.create_job()
    second_id, second = manager.create_job()
    assert first_id != second_id
    assert first.is_dir() and second.is_dir()
    assert manager.get_job_path(first_id) == first
    if os.name == "posix":
        assert first.stat().st_mode & 0o777 == 0o700
        assert (first / ".astra-sandbox.json").stat().st_mode & 0o777 == 0o600


def test_manager_enforces_active_job_capacity(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes", max_jobs=1)
    job_id, _ = manager.create_job()
    with pytest.raises(SandboxCapacityError):
        manager.create_job()
    manager.cleanup_job(job_id)
    manager.create_job()


def test_cleanup_removes_only_valid_manager_owned_job(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes")
    job_id, job = manager.create_job()
    (job / "result.txt").write_text("temporary", encoding="utf-8")
    assert manager.cleanup_job(job_id)
    assert not job.exists()
    with pytest.raises(SandboxIntegrityError):
        manager.cleanup_job(job_id)


def test_cleanup_refuses_unmarked_or_forged_directories(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes")
    forged = manager.root / "not-managed"
    forged.mkdir()
    with pytest.raises(SandboxIntegrityError):
        manager.cleanup_job("not-managed")
    (forged / ".astra-sandbox.json").write_text(json.dumps({"job_id": "other", "created_at": time.time()}), encoding="utf-8")
    with pytest.raises(SandboxIntegrityError):
        manager.cleanup_job("not-managed")
    assert forged.exists()


def test_manager_rejects_traversal_and_symlinked_job(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes")
    with pytest.raises(ValueError):
        manager.get_job_path("../outside")
    outside = tmp_path / "outside"
    outside.mkdir()
    link = manager.root / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are unavailable on this runner.")
    with pytest.raises(SandboxIntegrityError):
        manager.get_job_path("link")
    assert outside.exists()


def test_expired_cleanup_removes_only_expired_managed_jobs(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes", ttl_seconds=60)
    old_id, old_path = manager.create_job()
    new_id, new_path = manager.create_job()
    old_marker = old_path / ".astra-sandbox.json"
    old_data = json.loads(old_marker.read_text(encoding="utf-8"))
    old_data["created_at"] = 100.0
    old_marker.write_text(json.dumps(old_data), encoding="utf-8")
    removed = manager.cleanup_expired(now=200.0)
    assert removed == [old_id]
    assert not old_path.exists()
    assert new_path.exists()
    assert manager.get_job_path(new_id) == new_path


def test_executor_requires_explicit_capabilities_before_execution(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    executor = SandboxExecutor(workspace, approval_check=lambda *_: True)
    with pytest.raises(PermissionError):
        executor.run_python("task.py", "token")


def test_executor_rejects_network_and_host_capabilities(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    network = SandboxPermissions(subprocesses=True, write_workspace=True, network=True)
    with pytest.raises(PermissionError, match="Sieć"):
        SandboxExecutor(workspace, permissions=network, approval_check=lambda *_: True)
    host = SandboxPermissions(subprocesses=True, write_workspace=True, host_filesystem=True)
    with pytest.raises(PermissionError, match="systemu hosta"):
        SandboxExecutor(workspace, permissions=host, approval_check=lambda *_: True)


def test_executor_requires_approval_provider(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "task.py").write_text("print(1)", encoding="utf-8")
    permissions = SandboxPermissions(subprocesses=True, write_workspace=True)
    executor = SandboxExecutor(workspace, permissions=permissions)
    with pytest.raises(PermissionError):
        executor.run_python("task.py", "token")



def test_manager_capacity_limit_is_thread_safe(tmp_path):
    import threading

    manager = SandboxManager(tmp_path / "sandboxes", max_jobs=1)
    barrier = threading.Barrier(2)
    outcomes = []

    def create():
        barrier.wait(timeout=3)
        try:
            manager.create_job()
            outcomes.append("created")
        except SandboxCapacityError:
            outcomes.append("full")

    threads = [threading.Thread(target=create) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    assert all(not thread.is_alive() for thread in threads)
    assert sorted(outcomes) == ["created", "full"]
    assert len(manager._active_ids()) == 1


@pytest.mark.parametrize("bad_now", [float("nan"), float("inf"), float("-inf"), True, 10**400])
def test_expired_cleanup_rejects_non_finite_or_invalid_clock(tmp_path, bad_now):
    manager = SandboxManager(tmp_path / "sandboxes")
    with pytest.raises(ValueError):
        manager.cleanup_expired(now=bad_now)


def test_manager_rejects_forged_non_finite_or_boolean_creation_time(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes")
    job_id, job = manager.create_job()
    marker = job / ".astra-sandbox.json"
    data = json.loads(marker.read_text(encoding="utf-8"))
    data["created_at"] = float("nan")
    marker.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SandboxIntegrityError):
        manager.get_job_path(job_id)


def test_manager_rejects_oversized_ownership_marker(tmp_path):
    manager = SandboxManager(tmp_path / "sandboxes")
    job_id, job = manager.create_job()
    marker = job / ".astra-sandbox.json"
    marker.write_text(" " * 4097, encoding="utf-8")
    with pytest.raises(SandboxIntegrityError):
        manager.get_job_path(job_id)


def test_executor_validates_permission_and_approval_provider_types(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    with pytest.raises(TypeError):
        SandboxExecutor(workspace, permissions=object())
    with pytest.raises(TypeError):
        SandboxExecutor(workspace, approval_check="not-callable")
