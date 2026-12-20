# Astra AI — rejestr agentów

`AgentManager` jest lokalnym rejestrem instancji agentów. Rejestr nie uruchamia nowych modeli ani nie aktywuje dostawcy AI.

## Stany

- `ready` — runner jest zarejestrowany i jawnie dostępny do wywołania.
- `disabled` — runner istnieje, ale `run()` odmawia wykonania.
- `planned` — rola jest widoczna w katalogu, ale nie ma implementacji i nie może zostać uruchomiona.

Domyślnie `general` i `planner` są `disabled`, gdy `BaseAgent` używa `UnconfiguredModel`. Role `analyst`, `coordinator`, `debugger`, `programmer`, `researcher`, `reviewer` i `tester` są `planned`.

## Zasady

- Rejestracja wymaga unikalnego klucza, nazwy, opisu i jawnego statusu.
- Rola `planned` nie może mieć runnera; status `ready` lub `disabled` wymaga runnera.
- `enable()` nie włączy BaseAgent ani Planisty, gdy AI Gateway jest niez skonfigurowany.
- `run()` wykonuje tylko rekord w stanie `ready` i wymaga tekstowego zadania oraz tekstowego wyniku.
- Rejestr jest chroniony blokadą wątkową; stan jest procesowy i nie jest jeszcze trwale zapisywany.
- `AgentOrchestrator` uruchamia od 1 do 3 gotowych ról sekwencyjnie; `AgentManager.run_sequence()` blokuje przeplatanie przez inne uruchomienia tego samego rejestru. Role specjalistyczne pozostają `planned` do jawnego włączenia po konfiguracji istniejącego modelu. Nie ma równoległego uruchamiania ani dodatkowych dostawców.

## Przykład

```python
from agents import AgentManager, BaseAgent, UnconfiguredModel

manager = AgentManager(BaseAgent(model=UnconfiguredModel()))
for agent in manager.list_agents():
    print(agent.key, agent.status)
```

W aktualnej konfiguracji powyższy przykład pokaże agentów ogólnego przeznaczenia i planistę jako wyłączonych, a role specjalistyczne jako planowane.


## Współbieżność i limity zasobów

- `AgentManager` wykonuje maksymalnie jedno zadanie naraz w obrębie rejestru. Zapobiega to równoległemu modyfikowaniu wspólnej historii `BaseAgent` używanej przez role general/planner.
- Próba uruchomienia kolejnego zadania podczas aktywnego wykonania kończy się `AgentBusyError`; nie jest kolejkowana ani automatycznie ponawiana.
- `disable()` odmawia zmiany stanu agenta, którego zadanie nadal działa. Po zakończeniu zadania wyłączenie jest możliwe.
- Slot wykonania jest zwalniany w `finally`, także po wyjątku runnera.
- Zadanie ma limit 256 KiB UTF-8, a wynik limit 1 MiB UTF-8. Nieprawidłowy Unicode i nadmierne payloady są odrzucane.
- Limit jest procesowy i nie zastępuje limitów OS, sandboxa ani limitów czasu modelu. Runner, który zawiesi się bezterminowo, nadal blokuje pojedynczy slot; timeout musi być egzekwowany przez konkretny executor.


## Specjalistyczne role i orkiestracja
- Role `analyst`, `coordinator`, `debugger`, `programmer`, `researcher`, `reviewer` i `tester` można jawnie materializować z tym samym obiektem modelu i tym samym ToolExecutor co agent bazowy. Nie powstaje drugi model, nowy klucz API ani nowy dostawca.
- Materializacja wymaga skonfigurowanego modelu; przy `UnconfiguredModel` rola pozostaje `planned` i nie może zostać uruchomiona.
- `AgentManager.run_sequence()` przyjmuje od 1 do 3 unikalnych, gotowych ról, wykonuje je sekwencyjnie i blokuje przeplatanie przez inne wywołania tego rejestru. Wstępnie sprawdza wszystkie role przed pierwszym uruchomieniem.
- `AgentOrchestrator` zwraca lokalny raport z maksymalnie trzema opiniami. Nie zapisuje go automatycznie do pamięci ani nie deklaruje, że role pracują równolegle.
