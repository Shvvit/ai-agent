from __future__ import annotations

from dataclasses import dataclass

from core.exceptions import (
    AstraError,
    ConflictError,
    DependencyUnavailableError,
    InvalidInputError,
    PermissionDeniedError,
    ResourceLimitError,
)


@dataclass(frozen=True, slots=True)
class ErrorInfo:
    code: str
    message: str
    retryable: bool
    exception_type: str


class ErrorHandler:
    """Map internal exceptions to stable, sanitized error contracts.

    This classifier never retries operations and never returns raw exception
    messages, which may contain secrets, paths or customer-provided content.
    """

    @staticmethod
    def classify(error: BaseException) -> ErrorInfo:
        if not isinstance(error, BaseException):
            raise TypeError("error musi być wyjątkiem.")
        if isinstance(error, AstraError):
            return ErrorInfo(
                code=error.code,
                message=error.public_message,
                retryable=error.retryable,
                exception_type=type(error).__name__,
            )
        if isinstance(error, PermissionError):
            return ErrorInfo("permission_denied", "Operacja nie jest dozwolona.", False, type(error).__name__)
        if isinstance(error, (ValueError, TypeError)):
            return ErrorInfo("invalid_input", "Dane wejściowe są nieprawidłowe.", False, type(error).__name__)
        if isinstance(error, FileNotFoundError):
            return ErrorInfo("not_found", "Nie znaleziono wymaganego zasobu.", False, type(error).__name__)
        if isinstance(error, (TimeoutError, ConnectionError)):
            return ErrorInfo("dependency_unavailable", "Wymagana usługa jest chwilowo niedostępna.", True, type(error).__name__)
        if isinstance(error, OSError):
            return ErrorInfo("io_error", "Operacja wejścia/wyjścia nie powiodła się.", False, type(error).__name__)
        return ErrorInfo("internal_error", "Wewnętrzny błąd Astra.", False, type(error).__name__)


__all__ = [
    "ErrorHandler", "ErrorInfo", "AstraError", "InvalidInputError",
    "PermissionDeniedError", "ResourceLimitError",
    "DependencyUnavailableError", "ConflictError",
]
