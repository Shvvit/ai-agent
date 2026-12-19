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
- Rejestr nie jest orkiestratorem wielu agentów. Nie wykonuje zadań samodzielnie ani nie uruchamia agentów planowanych.

## Przykład

```python
from agents import AgentManager, BaseAgent, UnconfiguredModel

manager = AgentManager(BaseAgent(model=UnconfiguredModel()))
for agent in manager.list_agents():
    print(agent.key, agent.status)
```

W aktualnej konfiguracji powyższy przykład pokaże agentów ogólnego przeznaczenia i planistę jako wyłączonych, a role specjalistyczne jako planowane.
