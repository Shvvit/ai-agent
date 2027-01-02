"""Remote model gateway primitives for Astra AI.

The package never performs local inference. Network calls remain disabled unless
AI_ENABLED is explicitly enabled and all credential and pricing safeguards pass.
"""

from models.budget import BudgetExceededError, BudgetLedger
from models.client import ModelDisabledError, RemoteModelClient

__all__ = [
    "BudgetExceededError",
    "BudgetLedger",
    "ModelDisabledError",
    "RemoteModelClient",
]
