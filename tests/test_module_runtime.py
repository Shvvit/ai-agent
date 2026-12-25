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
    with pytest.raises(ModuleRuntimeError) as not_ready:
        runtime.enable("future")
    assert not_ready.value.code == "module_not_ready"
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
        ("stop", "app"), ("stop", "security"), ("stop", "core"),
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


def test_missing_dependency_adapter_prevents_dependent_start():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core"),
        "app": adapter(events, "app"),
    })
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.start("app")
    assert error.value.code == "adapter_missing"
    assert events == [("start", "core"), ("stop", "core")]
    assert runtime.snapshot("app")[0].lifecycle is ModuleLifecycle.STOPPED


def test_disable_active_module_with_dependent_does_not_change_enablement():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core"),
        "security": adapter(events, "security"),
        "app": adapter(events, "app"),
    })
    runtime.start("app")
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.disable("security")
    assert error.value.code == "running_dependents"
    security = runtime.snapshot("security")[0]
    assert security.lifecycle is ModuleLifecycle.RUNNING
    assert security.enabled is True


def test_health_reports_failed_module_without_exception_text():
    events = []
    runtime = ModuleRuntime(catalog(), {"core": adapter(events, "core", fail_start=True)})
    with pytest.raises(ModuleRuntimeError):
        runtime.start("core")
    health = runtime.health()
    assert health["healthy"] is False
    assert health["modules"][0]["error_code"] == "start_failed"
    assert "private path" not in repr(health)


def test_failed_module_requires_explicit_reset_before_retry():
    events = []
    runtime = ModuleRuntime(catalog(), {"core": adapter(events, "core", fail_start=True)})
    with pytest.raises(ModuleRuntimeError) as first:
        runtime.start("core")
    assert first.value.code == "start_failed"
    with pytest.raises(ModuleRuntimeError) as blocked:
        runtime.start("core")
    assert blocked.value.code == "failed_module_requires_recovery"
    runtime.reset_failed("core")
    assert runtime.snapshot("core")[0].lifecycle is ModuleLifecycle.STOPPED
    with pytest.raises(ModuleRuntimeError):
        runtime.start("core")


def test_start_failure_cleanup_failure_is_reported_without_raw_details():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core", fail_start=True, fail_stop=True),
    })
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.start("core")
    assert error.value.code == "start_cleanup_failed"
    snapshot = runtime.snapshot("core")[0]
    assert snapshot.lifecycle is ModuleLifecycle.FAILED
    assert snapshot.error_code == "start_cleanup_failed"
    assert "private" not in str(error.value)


def test_stop_all_uses_reverse_dependency_order_and_is_idempotent():
    events = []
    runtime = ModuleRuntime(catalog(), {
        "core": adapter(events, "core"),
        "security": adapter(events, "security"),
        "app": adapter(events, "app"),
    })
    assert runtime.start("app") == ("core", "security", "app")
    assert runtime.stop_all() == ("app", "security", "core")
    assert runtime.stop_all() == ()
    assert events == [
        ("start", "core"), ("start", "security"), ("start", "app"),
        ("stop", "app"), ("stop", "security"), ("stop", "core"),
    ]
    states = {item.key: item.lifecycle for item in runtime.snapshot()}
    assert states["core"] is ModuleLifecycle.STOPPED
    assert states["security"] is ModuleLifecycle.STOPPED
    assert states["app"] is ModuleLifecycle.STOPPED
    assert states["future"] is ModuleLifecycle.DISABLED


def test_stop_all_continues_independent_shutdown_and_keeps_dependencies_running():
    events = []
    custom = ModuleCatalog((
        ModuleDefinition("core", "Core", "ready_local", "core", (), ()),
        ModuleDefinition("app", "App", "partial", "app", (), (), ("core",)),
        ModuleDefinition("independent", "Independent", "partial", "independent", (), ()),
    ))
    runtime = ModuleRuntime(custom, {
        "core": adapter(events, "core"),
        "app": adapter(events, "app", fail_stop=True),
        "independent": adapter(events, "independent"),
    })
    runtime.start("app")
    runtime.start("independent")
    with pytest.raises(ModuleRuntimeError) as error:
        runtime.stop_all()
    assert error.value.code == "stop_failed"
    states = {item.key: item.lifecycle for item in runtime.snapshot()}
    assert states["app"] is ModuleLifecycle.RUNNING
    assert states["core"] is ModuleLifecycle.RUNNING
    assert states["independent"] is ModuleLifecycle.STOPPED
    assert ("stop", "independent") in events
    assert ("stop", "core") not in events
    assert "private stop failure" not in str(error.value)
