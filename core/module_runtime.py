from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import StrEnum
from typing import Callable, Mapping

from core.module_catalog import DEFAULT_MODULE_CATALOG, ModuleCatalog, ModuleDefinition


class ModuleLifecycle(StrEnum):
    DISABLED = "disabled"
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ModuleAdapter:
    """Explicit local lifecycle hooks; construction and import have no side effects."""

    start: Callable[[], None]
    stop: Callable[[], None]


@dataclass(frozen=True, slots=True)
class ModuleRuntimeSnapshot:
    key: str
    catalog_status: str
    lifecycle: ModuleLifecycle
    enabled: bool
    dependencies: tuple[str, ...]
    error_code: str | None


class ModuleRuntimeError(RuntimeError):
    """Stable, non-sensitive lifecycle error."""

    def __init__(self, code: str, module_key: str) -> None:
        self.code = code
        self.module_key = module_key
        super().__init__(f"Module lifecycle operation failed ({code}): {module_key}")


class ModuleRuntime:
    """Synchronous, in-process module lifecycle coordinator.

    The runtime never discovers/imports modules, starts workers, opens network
    connections or persists configuration. Only explicitly supplied adapters
    can run, and all lifecycle operations are serialized by one re-entrant lock.
    """

    _STARTABLE = frozenset({"ready_local", "partial"})

    def __init__(
        self,
        catalog: ModuleCatalog = DEFAULT_MODULE_CATALOG,
        adapters: Mapping[str, ModuleAdapter] | None = None,
        *,
        enabled_modules: set[str] | frozenset[str] | None = None,
    ) -> None:
        if not isinstance(catalog, ModuleCatalog):
            raise TypeError("catalog musi być instancją ModuleCatalog.")
        if adapters is None:
            adapters = {}
        if not isinstance(adapters, Mapping):
            raise TypeError("adapters musi być mapowaniem.")
        unknown_adapters = set(adapters) - {m.key for m in catalog.list_modules()}
        if unknown_adapters:
            raise ValueError(f"Adaptery dla nieznanych modułów: {sorted(unknown_adapters)}")
        for key, adapter in adapters.items():
            if not isinstance(key, str) or not isinstance(adapter, ModuleAdapter):
                raise TypeError("Każdy adapter musi być ModuleAdapter pod tekstowym kluczem.")
            if not callable(adapter.start) or not callable(adapter.stop):
                raise TypeError("Hooki adaptera muszą być callable.")

        if enabled_modules is None:
            enabled = {
                module.key for module in catalog.list_modules()
                if module.status in self._STARTABLE
            }
        else:
            if not isinstance(enabled_modules, (set, frozenset)):
                raise TypeError("enabled_modules musi być set lub frozenset.")
            enabled = set(enabled_modules)
            unknown = enabled - {m.key for m in catalog.list_modules()}
            if unknown:
                raise ValueError(f"Nieznane moduły w enabled_modules: {sorted(unknown)}")
            blocked = {
                module.key for module in catalog.list_modules()
                if module.status not in self._STARTABLE
            } & enabled
            if blocked:
                raise ValueError(f"Moduły niegotowe nie mogą być włączone: {sorted(blocked)}")

        self._catalog = catalog
        self._adapters = dict(adapters)
        self._enabled = enabled
        self._states = {
            module.key: ModuleLifecycle.STOPPED if module.key in enabled
            else ModuleLifecycle.DISABLED
            for module in catalog.list_modules()
        }
        self._errors: dict[str, str | None] = {m.key: None for m in catalog.list_modules()}
        self._lock = threading.RLock()

    def _definition(self, key: str) -> ModuleDefinition:
        try:
            return self._catalog.get(key)
        except (KeyError, TypeError):
            raise ModuleRuntimeError("unknown_module", str(key)) from None

    def _require_enabled(self, key: str) -> None:
        if key not in self._enabled:
            raise ModuleRuntimeError("module_disabled", key)
        definition = self._definition(key)
        if definition.status not in self._STARTABLE:
            raise ModuleRuntimeError("module_not_ready", key)

    def _start_one(self, key: str) -> None:
        state = self._states[key]
        if state is ModuleLifecycle.RUNNING:
            return
        if state is ModuleLifecycle.FAILED:
            raise ModuleRuntimeError("failed_module_requires_recovery", key)
        self._require_enabled(key)
        adapter = self._adapters.get(key)
        if adapter is None:
            self._errors[key] = "adapter_missing"
            self._states[key] = ModuleLifecycle.FAILED
            raise ModuleRuntimeError("adapter_missing", key)
        self._states[key] = ModuleLifecycle.STARTING
        self._errors[key] = None
        try:
            adapter.start()
        except Exception:
            # start() may have partially acquired resources before failing.
            # Attempt local cleanup, but keep the module FAILED until reviewed.
            cleanup_failed = False
            try:
                adapter.stop()
            except Exception:
                cleanup_failed = True
            self._states[key] = ModuleLifecycle.FAILED
            self._errors[key] = (
                "start_cleanup_failed" if cleanup_failed else "start_failed"
            )
            raise ModuleRuntimeError(self._errors[key] or "start_failed", key) from None
        self._states[key] = ModuleLifecycle.RUNNING

    def _start_recursive(self, key: str, started: list[str]) -> None:
        definition = self._definition(key)
        self._require_enabled(key)
        for dependency in definition.dependencies:
            self._start_recursive(dependency, started)
        if self._states[key] is not ModuleLifecycle.RUNNING:
            self._start_one(key)
            started.append(key)

    def start(self, key: str) -> tuple[str, ...]:
        """Start a module and its dependencies in catalog dependency order."""
        with self._lock:
            started: list[str] = []
            try:
                self._start_recursive(key, started)
            except ModuleRuntimeError:
                # Roll back only dependencies started by this call. A failed
                # stop remains RUNNING so the runtime never reports false safety.
                for started_key in reversed(started):
                    try:
                        self._stop_one(started_key)
                    except ModuleRuntimeError:
                        pass
                raise
            return tuple(started)

    def _running_dependents(self, key: str) -> tuple[str, ...]:
        dependents = []
        for module in self._catalog.list_modules():
            if self._states[module.key] is not ModuleLifecycle.RUNNING:
                continue
            if key in module.dependencies:
                dependents.append(module.key)
        return tuple(sorted(dependents))

    def _stop_one(self, key: str) -> None:
        if self._states[key] in {ModuleLifecycle.STOPPED, ModuleLifecycle.DISABLED}:
            return
        if self._states[key] is not ModuleLifecycle.RUNNING:
            raise ModuleRuntimeError("invalid_lifecycle_state", key)
        dependents = self._running_dependents(key)
        if dependents:
            self._errors[key] = "running_dependents"
            raise ModuleRuntimeError("running_dependents", key)
        adapter = self._adapters.get(key)
        if adapter is None:
            self._errors[key] = "adapter_missing"
            raise ModuleRuntimeError("adapter_missing", key)
        self._states[key] = ModuleLifecycle.STOPPING
        try:
            adapter.stop()
        except Exception:
            # Stop outcome is unknown: preserve RUNNING, not a false STOPPED.
            self._states[key] = ModuleLifecycle.RUNNING
            self._errors[key] = "stop_failed"
            raise ModuleRuntimeError("stop_failed", key) from None
        self._states[key] = (
            ModuleLifecycle.STOPPED if key in self._enabled
            else ModuleLifecycle.DISABLED
        )
        self._errors[key] = None

    def stop(self, key: str) -> None:
        with self._lock:
            self._definition(key)
            self._stop_one(key)

    def stop_all(self) -> tuple[str, ...]:
        """Stop every running module in reverse dependency order.

        Independent modules are still given a shutdown attempt if another
        module fails. Dependencies remain running when a dependent could not
        be stopped, because _stop_one enforces that safety invariant. The
        caller receives the first stable error and can inspect health() for
        per-module failure codes; adapter exception text is never exposed.
        """
        with self._lock:
            ordered: list[str] = []
            visited: set[str] = set()

            def visit(key: str) -> None:
                if key in visited:
                    return
                visited.add(key)
                for dependency in self._definition(key).dependencies:
                    visit(dependency)
                ordered.append(key)

            for module in self._catalog.list_modules():
                visit(module.key)

            stopped: list[str] = []
            first_error: ModuleRuntimeError | None = None
            for key in reversed(ordered):
                if self._states[key] is not ModuleLifecycle.RUNNING:
                    continue
                try:
                    self._stop_one(key)
                    stopped.append(key)
                except ModuleRuntimeError as exc:
                    if first_error is None:
                        first_error = exc

            if first_error is not None:
                raise first_error
            return tuple(stopped)

    def enable(self, key: str) -> None:
        with self._lock:
            definition = self._definition(key)
            if definition.status not in self._STARTABLE:
                raise ModuleRuntimeError("module_not_ready", key)
            self._enabled.add(key)
            if self._states[key] is ModuleLifecycle.DISABLED:
                self._states[key] = ModuleLifecycle.STOPPED
            self._errors[key] = None

    def reset_failed(self, key: str) -> None:
        """Explicitly clear a failed state after an operator-reviewed recovery."""
        with self._lock:
            self._definition(key)
            if self._states[key] is not ModuleLifecycle.FAILED:
                raise ModuleRuntimeError("module_not_failed", key)
            if self._running_dependents(key):
                raise ModuleRuntimeError("running_dependents", key)
            self._states[key] = (
                ModuleLifecycle.STOPPED if key in self._enabled
                else ModuleLifecycle.DISABLED
            )
            self._errors[key] = None

    def disable(self, key: str) -> None:
        with self._lock:
            self._definition(key)
            if self._states[key] is ModuleLifecycle.RUNNING:
                self._stop_one(key)
            if self._states[key] is ModuleLifecycle.FAILED:
                raise ModuleRuntimeError("failed_module_requires_recovery", key)
            self._enabled.discard(key)
            self._states[key] = ModuleLifecycle.DISABLED
            self._errors[key] = None

    def snapshot(self, key: str | None = None) -> tuple[ModuleRuntimeSnapshot, ...]:
        with self._lock:
            modules = (self._definition(key),) if key is not None else self._catalog.list_modules()
            return tuple(
                ModuleRuntimeSnapshot(
                    key=module.key,
                    catalog_status=module.status,
                    lifecycle=self._states[module.key],
                    enabled=module.key in self._enabled,
                    dependencies=module.dependencies,
                    error_code=self._errors[module.key],
                )
                for module in modules
            )

    def health(self) -> dict[str, object]:
        """Return bounded, secret-free runtime diagnostics."""
        with self._lock:
            snapshots = self.snapshot()
            counts = {state.value: 0 for state in ModuleLifecycle}
            for item in snapshots:
                counts[item.lifecycle.value] += 1
            return {
                "total": len(snapshots),
                "states": counts,
                "healthy": all(item.lifecycle is not ModuleLifecycle.FAILED for item in snapshots),
                "modules": [
                    {
                        "key": item.key,
                        "state": item.lifecycle.value,
                        "enabled": item.enabled,
                        "error_code": item.error_code,
                    }
                    for item in snapshots
                ],
            }
