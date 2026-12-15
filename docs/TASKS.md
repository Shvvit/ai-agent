# Zarządzanie zadaniami

Astra przechowuje zadania w lokalnej bazie SQLite przez `storage.task_store.TaskStore`.
Warstwa `core.task_manager.TaskManager` udostępnia walidowany cykl życia:

- `create` — tworzy zadanie w stanie `queued`, walidując tytuł i payload JSON;
- `claim_next` — atomowo pobiera najstarsze zadanie przez magazyn, zapobiegając
  równoległemu przydzieleniu tego samego zadania;
- `pause` / `resume` — przełącza zadanie między `running`, `paused` i `queued`
  zgodnie z dozwolonymi przejściami;
- `cancel` — anuluje zadanie oczekujące lub uruchomione;
- `retry` — ponawia wyłącznie zadanie w stanie `failed`;
- `recover_interrupted` — odzyskuje zadania pozostawione w stanie `running` po awarii.

Ta warstwa nie wykonuje kodu ani payloadu. Wykonanie musi przejść przez osobny
pipeline uprawnień, audytu i izolowanego executora. Stan `paused` jest stanem
trwałym; zatrzymanie już działającego procesu wymaga współpracy workera z
mechanizmem anulowania i nie jest realizowane przez samą zmianę rekordu SQLite.

Zadania są dostarczane w modelu at-least-once. Handler wykonujący skutki uboczne
musi być idempotentny.
