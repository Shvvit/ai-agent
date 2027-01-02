# Magistrala zdarzeń Astra

`core.event_bus.EventBus` udostępnia synchroniczne zdarzenia wewnątrz jednego procesu.

## Kontrakt
- Nazwy zdarzeń: 2–96 znaków, lowercase z kropką, myślnikiem lub podkreśleniem.
- Payload jest mapą JSON, maksymalnie 64 KiB domyślnie; NaN, Infinity i obiekty Pythona są odrzucane.
- Zdarzenie zawiera losowy identyfikator, czas UTC i opcjonalny correlation ID.
- Subskrypcje mogą filtrować po dokładnej nazwie lub odbierać wszystkie zdarzenia.
- Wyjątek jednego handlera nie przerywa pozostałych. Wynik zawiera identyfikatory handlerów, które zawiodły, bez tekstu wyjątków.
- Historia jest opcjonalna i ograniczona do 256 zdarzeń domyślnie.
- Callbacki są wywoływane poza blokadą; subskrypcje są migawką z chwili publikacji.

## Ograniczenia
To nie jest kolejka trwała, system retry ani gwarancja dostawy. Zdarzenia znikają po zakończeniu procesu. Handler działa synchronicznie i powinien być szybki; długie operacje należy delegować do istniejącego scheduler/worker. Nie publikuj sekretów ani pełnych danych osobowych w payloadzie.

The optional SQLite journal may be published to from multiple application threads. A single connection is shared with `check_same_thread=False` only because all connection access and close operations are serialized by the EventBus lock. The journal remains synchronous and bounded; it is not a worker queue. On startup, malformed, incompatible or excessively nested persisted JSON is rejected with a sanitized error and the SQLite handle is closed; the journal is never partially accepted as healthy history.
