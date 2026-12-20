from __future__ import annotations

from dataclasses import dataclass
import json
import re

from security.approval import Approval, ApprovalManager


@dataclass(frozen=True)
class PermissionDecision:
    allowed: bool
    reason: str


class PermissionManager:
    """Explicit deny-by-default permission facade backed by one-use approvals."""

    def __init__(self, approvals: ApprovalManager | None = None) -> None:
        self.approvals = approvals or ApprovalManager()

    def request_approval(self, action: str) -> Approval:
        return self.approvals.issue(action)

    def authorize(self, action: str, token: str | None = None, *, requires_approval: bool = True) -> PermissionDecision:
        if not isinstance(action, str) or not action.strip():
            return PermissionDecision(False, "Nieprawidłowa akcja.")
        if not requires_approval:
            return PermissionDecision(True, "Operacja nie wymaga dodatkowej zgody.")
        if self.approvals.consume(token, action):
            return PermissionDecision(True, "Jednorazowa zgoda zaakceptowana.")
        return PermissionDecision(False, "Brak ważnej jednorazowej zgody.")


class ToolPermissionPolicy:
    """Per-agent least-privilege tool policy with synchronous human approval."""

    _RISKS = frozenset({"read_only", "workspace_write", "validation"})
    _TOOL_NAME = re.compile(r"[a-z][a-z0-9_]{1,63}\\Z")
    _MAX_DETAILS_BYTES = 8 * 1024

    def __init__(self, *, allowed_risks=("read_only", "validation", "workspace_write"),
                 approval_risks=("workspace_write",), approval_callback=None,
                 audit_required=True) -> None:
        if not isinstance(allowed_risks, tuple) or not isinstance(approval_risks, tuple):
            raise ValueError("Klasy ryzyka muszą być krotkami.")
        if any(not isinstance(item, str) or item not in self._RISKS for item in allowed_risks + approval_risks):
            raise ValueError("Nieznana klasa ryzyka.")
        if not set(approval_risks).issubset(allowed_risks):
            raise ValueError("Klasy wymagające zgody muszą być dozwolone przez politykę.")
        if approval_callback is not None and not callable(approval_callback):
            raise TypeError("approval_callback musi być funkcją.")
        if not isinstance(audit_required, bool):
            raise ValueError("audit_required musi być bool.")
        self.allowed_risks = frozenset(allowed_risks)
        self.approval_risks = frozenset(approval_risks)
        self.approval_callback = approval_callback
        self.audit_required = audit_required

    @classmethod
    def _safe_details(cls, details):
        """Return a detached, bounded JSON object suitable for an approval UI."""
        if details is None:
            details = {}
        if not isinstance(details, dict) or any(not isinstance(key, str) for key in details):
            return None
        try:
            encoded = json.dumps(details, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > cls._MAX_DETAILS_BYTES:
                return None
            detached = json.loads(encoded)
        except (TypeError, ValueError, OverflowError, RecursionError):
            return None
        return detached if isinstance(detached, dict) else None

    def authorize(self, tool, risk, *, details=None, audit_available=True):
        if not isinstance(tool, str) or self._TOOL_NAME.fullmatch(tool) is None:
            return PermissionDecision(False, "invalid_request")
        if not isinstance(risk, str) or risk not in self._RISKS or risk not in self.allowed_risks:
            return PermissionDecision(False, "risk_not_allowed")
        if not isinstance(audit_available, bool):
            return PermissionDecision(False, "audit_unavailable")
        safe_details = self._safe_details(details)
        if safe_details is None:
            return PermissionDecision(False, "invalid_request")
        if self.audit_required and not audit_available:
            return PermissionDecision(False, "audit_unavailable")
        if risk not in self.approval_risks:
            return PermissionDecision(True, "allowed_by_policy")
        if self.approval_callback is None:
            return PermissionDecision(False, "approval_unavailable")
        try:
            approved = self.approval_callback(tool, safe_details)
        except Exception:
            approved = False
        granted = approved is True
        return PermissionDecision(granted, "approved_once" if granted else "approval_denied")
