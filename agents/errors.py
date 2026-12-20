from __future__ import annotations

class AgentError(RuntimeError):
    """Base exception for the Astra agent registry."""

class AgentUnavailableError(AgentError):
    """Raised when an agent is disabled or not implemented."""


class AgentBusyError(AgentError):
    """Raised when an agent operation conflicts with active work."""
