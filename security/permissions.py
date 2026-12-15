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
