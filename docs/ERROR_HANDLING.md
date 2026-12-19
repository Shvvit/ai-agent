# Obsługa błędów Astra

`core.error_handler.ErrorHandler` mapuje wyjątki na stabilny kontrakt: kod, bezpieczny komunikat, informację o możliwości ponowienia i typ wyjątku.

## Zasady
- Treść surowego wyjątku nigdy nie trafia do publicznego komunikatu.
- Wyjątki domenowe dziedziczą po `AstraError` i definiują stabilny `code`, bezpieczny `public_message` oraz `retryable`.
- Timeouty i problemy połączeń są oznaczane jako potencjalnie ponawialne; klasyfikator sam nie wykonuje retry.
- Błędy wejścia i uprawnień nie są ponawiane automatycznie.
- Logi diagnostyczne powinny używać kodu i correlation ID; nie zapisuj sekretów ani pełnych treści użytkownika.
