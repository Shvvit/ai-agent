from __future__ import annotations

import json
import hashlib

from tools.file_manager import FileManager
from tools.test_runner import TestRunner
from business.quality import inspect_static_html
from tools.registry import DEFAULT_TOOL_REGISTRY, ToolRegistry
from security.permissions import ToolPermissionPolicy


class ToolExecutor:
    """Wykonuje dozwolone narzędzia agenta."""

    def __init__(self, file_manager: FileManager | None = None, test_runner: TestRunner | None = None, *, registry: ToolRegistry | None = None, audit_log=None, permission_policy: ToolPermissionPolicy | None = None) -> None:
        if registry is not None and not isinstance(registry, ToolRegistry):
            raise TypeError("registry musi być instancją ToolRegistry.")
        if audit_log is not None and not callable(getattr(audit_log, "append", None)):
            raise TypeError("audit_log musi udostępniać metodę append.")
        self.files = file_manager or FileManager()
        self.tests = test_runner or TestRunner(workspace=self.files.workspace)
        self.registry = registry or DEFAULT_TOOL_REGISTRY
        # Optional by default to preserve side-effect-free standalone tool use.
        # The desktop Security module injects its verified local audit log.
        self.audit_log = audit_log
        if permission_policy is not None and not isinstance(permission_policy, ToolPermissionPolicy):
            raise TypeError("permission_policy musi być instancją ToolPermissionPolicy.")
        self.permission_policy = permission_policy

    def _audit(self, action: str, *, tool: str = "unknown", reason: str | None = None, risk: str = "unknown") -> None:
        if self.audit_log is None:
            return
        details = {"tool": tool, "risk": risk}
        if reason is not None:
            details["reason"] = reason
        self.audit_log.append(action, details=details)

    def record_denial(self, name: str, *, reason: str) -> None:
        """Record a rejected pre-dispatch model call without storing its payload."""
        safe_name = name if isinstance(name, str) and len(name) <= 64 and name.isascii() and name.replace("_", "").isalnum() else "unknown"
        safe_reason = reason if isinstance(reason, str) and reason.isascii() and reason.isalnum() and len(reason) <= 80 else "rejected"
        self._audit("tool.execution.denied", tool=safe_name, reason=safe_reason)

    def execute(self, name: str, arguments: dict) -> str:
        safe_name = name if isinstance(name, str) and len(name) <= 64 and name.isascii() and name.replace("_", "").isalnum() else "unknown"
        if not isinstance(arguments, dict):
            self._audit("tool.execution.denied", tool=safe_name, reason="invalid_arguments")
            raise ValueError("Argumenty narzędzia muszą być obiektem JSON.")
        if name == "run_python":
            self._audit("tool.execution.denied", tool="run_python", reason="not_model_callable")
            raise PermissionError("run_python nie jest dostępne przez interfejs narzędzi agenta.")
        try:
            self.registry.validate_arguments(name, arguments)
            spec = self.registry.get(name)
        except Exception as exc:
            self._audit("tool.execution.denied", tool=safe_name, reason=type(exc).__name__)
            raise
        # Record tool access intent without arguments, paths, prompts or file contents.
        # Audit failure blocks the operation so successful access is never silently unrecorded.
        self._audit("tool.execution.intent", tool=spec.name, risk=spec.risk)
        if self.permission_policy is not None:
            details = {}
            if name == "write_file":
                content = arguments.get("content")
                details = {
                    "path": arguments.get("path", ""),
                    "content_bytes": len(content.encode("utf-8")) if isinstance(content, str) else 0,
                    "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest() if isinstance(content, str) else "",
                }
            decision = self.permission_policy.authorize(
                spec.name, spec.risk, details=details, audit_available=self.audit_log is not None,
            )
            if not decision.allowed:
                self._audit("tool.execution.denied", tool=spec.name, risk=spec.risk, reason=decision.reason)
                raise PermissionError("Operacja zablokowana przez politykę uprawnień Astry.")
            if spec.risk in self.permission_policy.approval_risks:
                # Persist the approval decision before performing the side effect.
                # If this audit write fails, execution remains fail-closed.
                self._audit("tool.execution.approved", tool=spec.name, risk=spec.risk, reason="approved_once")
        if name == "write_file":
            path, content = arguments.get("path"), arguments.get("content")
            if not isinstance(path, str) or not isinstance(content, str):
                raise ValueError("write_file wymaga pól path i content.")
            return self.files.write_file(path, content)
        if name == "list_files":
            path, limit = arguments.get("path", "."), arguments.get("limit", 100)
            if not isinstance(path, str):
                raise ValueError("list_files wymaga tekstowego pola path.")
            return json.dumps(self.files.list_files(path, limit=limit), ensure_ascii=False)
        if name == "read_file":
            path = arguments.get("path")
            if not isinstance(path, str):
                raise ValueError("read_file wymaga pola path.")
            return self.files.read_file(path)
        if name == "validate_python_syntax":
            path = arguments.get("path")
            if not isinstance(path, str):
                raise ValueError("validate_python_syntax wymaga pola path.")
            result = self.tests.run_python(path)
            return json.dumps({"passed": result.success, "output": result.output}, ensure_ascii=False)
        if name == "validate_static_html":
            path = arguments.get("path")
            if not isinstance(path, str):
                raise ValueError("validate_static_html wymaga pola path.")
            target = self.files._safe_path(path)
            result = inspect_static_html(target)
            return json.dumps(result, ensure_ascii=False)
        raise ValueError(f"Nieznane narzędzie: {name}")

    def execute_json(self, name: str, arguments_json: str) -> str:
        arguments = json.loads(arguments_json)
        if not isinstance(arguments, dict):
            raise ValueError("Argumenty muszą być obiektem JSON.")
        return self.execute(name, arguments)
