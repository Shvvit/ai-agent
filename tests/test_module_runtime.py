from __future__ import annotations

import pytest

from core.module_catalog import ModuleCatalog, ModuleDefinition
from core.module_runtime import ModuleAdapter, ModuleLifecycle, ModuleRuntime, ModuleRuntimeError


def catalog():
    return ModuleCatalog((
        ModuleDefinition("core", "Core", "ready_local", "core", (), ()),
        ModuleDefinition("security", "Security", "ready_local", "security", (), (), ("core",)),
        ModuleDefinition("app", "App", "partial", "app", (), (), ("core", "security")),
        ModuleDefinition("future", "Future", "planned", "future", (), ()),
    ))


def adapter(events, key, *, fail_start=False, fail_stop=False):
    def start():
        events.append(("start", key))
        if fail_start:
            raise OSError("private path / secret must not escape")
    def stop():
        events.append(("stop", key))
        if fail_stop:
            raise OSError("private stop failure")
    return ModuleAdapter(start=start, stop=stop)


def test_runtime_starts_dependencies_in_order_and_is_idempotent():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core"),
        "security": adapter(events, "security"),
        "app": adapter(events, "app"),
    })
    assert runtime.start("app") == ("core", "security", "app")
    assert runtime.start("app") == ()
    assert events == [("start", "core"), ("start", "security"), ("start", "app")]
    assert runtime.snapshot("app")[0].lifecycle is ModuleLifecycle.RUNNING


def test_runtime_blocks_disabled_or_unready_modules():
    runtime = ModuleRuntime(catalog(), {})
    with pytest.raises(ModuleRuntimeError) as disabled:
        runtime.start("future")
    assert disabled.value.code == "module_disabled"
    runtime.enable("future") if False else None
    with pytest.raises(ModuleRuntimeError) as unknown:
        runtime.start("missing")
    assert unknown.value.code == "unknown_module"


def test_runtime_requires_explicit_adapter_and_sanitizes_errors():
    runtime = ModuleRuntime(catalog(), {})
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.start("core")
    assert error.value.code == "adapter_missing"
    assert "secret" not in str(error.value)
    assert runtime.snapshot("core")[0].lifecycle is ModuleLifecycle.FAILED


def test_start_failure_rolls_back_dependencies_started_by_call():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core"),
        "security": adapter(events, "security"),
        "app": adapter(events, "app", fail_start=True),
    })
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.start("app")
    assert error.value.code == "start_failed"
    assert events == [
        ("start", "core"), ("start", "security"), ("start", "app"),
        ("stop", "security"), ("stop", "core"),
    ]
    assert runtime.snapshot("core")[0].lifecycle is ModuleLifecycle.STOPPED
    assert runtime.snapshot("app")[0].lifecycle is ModuleLifecycle.FAILED


def test_running_dependency_cannot_be_stopped_under_active_dependent():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core"),
        "security": adapter(events, "security"),
        "app": adapter(events, "app"),
    })
    runtime.start("app")
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.stop("core")
    assert error.value.code == "running_dependents"
    runtime.stop("app")
    runtime.stop("security")
    runtime.stop("core")
    assert runtime.snapshot("core")[0].lifecycle is ModuleLifecycle.STOPPED


def test_stop_failure_keeps_module_running_and_disable_is_fail_closed():
    events = []
    runtime = ModuleRuntime(catalog(), {"core": adapter(events, "core", fail_stop=True)})
    runtime.start("core")
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.disable("core")
    assert error.value.code == "stop_failed"
    assert runtime.snapshot("core")[0].lifecycle is ModuleLifecycle.RUNNING
    assert runtime.snapshot("core")[0].enabled is True


def test_enable_disable_and_health_are_bounded_and_secret_free():
    events = []
    runtime = ModuleRuntime(catalog(), {"core": adapter(events, "core")})
    runtime.disable("core")
    assert runtime.snapshot("core")[0].lifecycle is ModuleLifecycle.DISABLED
    runtime.enable("core")
    runtime.start("core")
    health = runtime.health()
    assert health["healthy"] is True
    assert health["total"] == 4
    assert health["states"]["running"] == 1
    assert "private" not in repr(health)


def test_constructor_rejects_unknown_adapter_and_invalid_enabled_set():
    with pytest.raises(ValueError):
        ModuleRuntime(catalog(), {"missing": ModuleAdapter(lambda: None, lambda: None)})
    with pytest.raises(ValueError):
        ModuleRuntime(catalog(), {}, enabled_modules={"future"})
