from __future__ import annotations

"""Compatibility import for the secured, approval-gated process manager.

All operations are delegated to ManagedComputer. No shell execution or forced
termination is exposed by this module.
"""

from tools.managed_computer import ManagedComputer, ProcessInfo, ProcessStopResult


class ProcessManager(ManagedComputer):
    """Public process-manager name retained for tool and API integrations."""

    pass


__all__ = ["ProcessInfo", "ProcessStopResult", "ProcessManager", "ManagedComputer"]
