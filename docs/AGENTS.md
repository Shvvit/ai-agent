# Astra AI — rejestr agentów

`AgentManager` jest lokalnym rejestrem runnerów. Nie uruchamia nowych dostawców, nie tworzy dodatkowych kluczy API i nie aktywuje płatnych modeli.

## Stany

- `ready` — runner jest zarejestrowany i jawnie dostępny do wywołania.
- `disabled` — runner istnieje, ale `run()` odmawia wykonania.
- `planned` — rola jest widoczna w katalogu, lecz nie została jeszcze materializowana.

Przy `UnconfiguredModel` agent `general` i `planner` są domyślnie wyłączeni, a role specjalistyczne (`analyst`, `coordinator`, `debugger`, `programmer`, `researcher`, `reviewer`, `tester`) pozostają `planned`. Po skonfigurowaniu modelu istniejącego AI Gateway można jawnie materializować role specjalistyczne z tym samym obiektem modelu. Nie powstaje drugi model, nowy klucz ani nowy provider.

## Wykonywanie

- `AgentManager.run()` wykonuje pojedynczego gotowego runnera.
- `AgentManager.run_sequence()` uruchamia od 1 do 3 unikalnych gotowych ról sekwencyjnie, po wcześniejszym sprawdzeniu wszystkich ról.
- `AgentManager.run_parallel()` uruchamia od 1 do 3 niezależnych specjalistów równolegle. Wyniki zachowują kolejność wejściową.
- `AgentOrchestrator.run()` buduje ograniczony raport z sekwencyjnego przeglądu, a `AgentOrchestrator.run_parallel()` robi to samo dla niezależnych specjalistów.

## Granice bezpieczeństwa trybu równoległego

- Do trybu równoległego kwalifikują się wyłącznie role specjalistyczne; `general` i `planner` są odrzucane.
- Każda rola otrzymuje osobną instancję agenta z tym samym skonfigurowanym modelem, ale bez narzędzi workspace. Specjaliści nie mogą czytać ani modyfikować plików, wykonywać poleceń ani delegować rekurencyjnie.
- Manager wykonuje preflight wszystkich ról przed pierwszym wywołaniem modelu. Odrzuca duplikaty, współdzielone instancje i niestandardowe executory/registries, które mogłyby podmienić dispatch.
- Równoległość jest ograniczona do trzech workerów. Błędy są sanitizowane, a kolejność odpowiedzi pozostaje deterministyczna względem listy ról.
- Zadanie ma limit 256 KiB UTF-8, wynik pojedynczego runnera 1 MiB UTF-8, a raport orchestratora łącznie około 3 MiB. Nieprawidłowy Unicode i nadmierne payloady są odrzucane.
- Rejestr i blokady są procesowe; trwały stan delegacji i automatyczne wznowienie nie są jeszcze zaimplementowane.
- `run_python` nie jest narzędziem model-callable. Walidacja składni nie wykonuje kodu.

## Przykład

```python
manager = AgentManager(BaseAgent(model=configured_model))
manager.enable("analyst")
manager.enable("reviewer")
results = manager.run_parallel(("analyst", "reviewer"), "Przejrzyj wymagania")
```

Przykład zakłada, że `configured_model` jest już skonfigurowanym runnerem. Samo `enable()` nie aktywuje AI Gateway ani nie ustawia poświadczeń.
