from __future__ import annotations


class SandboxError(RuntimeError):
    """Base error for sandbox lifecycle and execution failures."""


class SandboxIntegrityError(SandboxError):
    """Raised when a sandbox directory is not owned by the manager."""


class SandboxCapacityError(SandboxError):
    """Raised when the configured sandbox capacity is exhausted."""
