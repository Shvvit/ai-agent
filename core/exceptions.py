from __future__ import annotations


class AstraError(Exception):
    """Base error with a stable public code and safe user-facing message."""

    code = "astra_error"
    public_message = "Wystąpił błąd Astra."
    retryable = False

    def __init__(self, internal_message: str | None = None) -> None:
        super().__init__(internal_message or self.public_message)


class InvalidInputError(AstraError):
    code = "invalid_input"
    public_message = "Dane wejściowe są nieprawidłowe."


class PermissionDeniedError(AstraError):
    code = "permission_denied"
    public_message = "Operacja nie jest dozwolona."


class ResourceLimitError(AstraError):
    code = "resource_limit"
    public_message = "Operacja przekracza dozwolone limity."


class DependencyUnavailableError(AstraError):
    code = "dependency_unavailable"
    public_message = "Wymagana usługa jest chwilowo niedostępna."
    retryable = True


class ConflictError(AstraError):
    code = "conflict"
    public_message = "Operacja koliduje z aktualnym stanem danych."
