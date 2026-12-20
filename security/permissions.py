from __future__ import annotations

from dataclasses import dataclass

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

    def __init__(self, *, allowed_risks=("read_only", "validation", "workspace_write"),
                 approval_risks=("workspace_write",), approval_callback=None,
                 audit_required=True) -> None:
        if not isinstance(allowed_risks, tuple) or not isinstance(approval_risks, tuple):
            raise ValueError("Klasy ryzyka muszą być krotkami.")
        if any(item not in self._RISKS for item in allowed_risks + approval_risks):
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

    def authorize(self, tool, risk, *, details=None, audit_available=True):
        if risk not in self._RISKS or risk not in self.allowed_risks:
            return PermissionDecision(False, "risk_not_allowed")
        if self.audit_required and not audit_available:
            return PermissionDecision(False, "audit_unavailable")
        if risk not in self.approval_risks:
            return PermissionDecision(True, "allowed_by_policy")
        if self.approval_callback is None:
            return PermissionDecision(False, "approval_unavailable")
        try:
            approved = self.approval_callback(tool, dict(details or {}))
        except Exception:
            approved = False
        return PermissionDecision(bool(approved), "approved_once" if approved else "approval_denied")
