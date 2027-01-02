# Autonomous Goal Completion — projekt implementacji

Status: IMPLEMENTATION IN PROGRESS (specyfikacja i izolowana gałąź przygotowane).
Gałąź: `feature/autonomous-goal-completion`, baza: `work/pc-first-no-model`.

## Cel

Dodać do Astra Agent tryb długotrwałej, autonomicznej realizacji celu. Agent ma kontynuować pracę przez wiele małych, weryfikowalnych kroków, zamiast uznawać pojedynczą odpowiedź lub pojedyncze wywołanie narzędzia za ukończenie celu.

To jest kontrolowana pętla wykonawcza, a nie obietnica nieograniczonego działania. Każde uruchomienie ma limity czasu, kroków, prób, budżetu i zasobów. Po osiągnięciu limitu zapisuje punkt wznowienia.

## Integracja z istniejącymi komponentami

Nie tworzyć równoległego systemu zadań. Ponownie wykorzystać:
- `AgentEngine` jako wykonawcę pojedynczego, kontrolowanego zadania;
- `Planner` i istniejący model jako źródło planu, bez aktywowania nowego dostawcy;
- `TaskStore` / `TaskManager` dla trwałego cyklu życia zadań;
- `AgentRunStore` jako wzorzec lease, heartbeat, fencing token i checkpointów;
- `AgentManager` / `AgentOrchestrator` do konsultacji ról specjalistycznych;
- `AuditLog`, `ExecutionGate`, `ToolPermissionPolicy` i istniejące sandboxy do kontroli skutków ubocznych.

## Docelowy cykl

1. **Intake** — przyjąć cel, kryteria akceptacji i ograniczenia.
2. **Plan** — wygenerować plan w ścisłym schemacie JSON; każdy krok ma ID, opis, zależności, ryzyko, kryterium ukończenia i strategię testu.
3. **Validate plan** — odrzucić niepoprawny JSON, duplikaty ID, cykle zależności, nieznane typy działań, nieosiągalne kryteria i plan przekraczający limity.
4. **Execute** — wybierać tylko kroki, których zależności są ukończone. Każdy krok ma osobny checkpoint.
5. **Verify** — wymagać dowodu: testu, walidatora, sprawdzenia pliku, wyniku narzędzia albo jawnego odbioru człowieka. Sama deklaracja modelu nie jest dowodem.
6. **Repair** — w razie błędu tworzyć ograniczone zadanie naprawcze, uruchomić ponownie odpowiedni test i zachować historię prób.
7. **Replan** — po wykryciu braków lub zmiany założeń aktualizować plan w kontrolowany sposób, zachowując zakończone kroki i historię zmian.
8. **Checkpoint / resume** — przy restarcie lub limicie wznowić od pierwszego niezakończonego kroku; nie powtarzać kroków zakończonych bez potrzeby.
9. **Final audit** — zweryfikować wszystkie kryteria akceptacji, testy, znane problemy i bramki wymagające człowieka.

## Reguły zakończenia

Cel może otrzymać status `succeeded` wyłącznie, gdy:
- każde obowiązkowe kryterium akceptacji ma zapisany dowód;
- wszystkie obowiązkowe kroki są `succeeded`;
- wymagane testy/walidatory przeszły;
- nie istnieje nierozwiązany błąd krytyczny lub wysoki;
- wynik nie zależy od niepotwierdzonego działania zewnętrznego.

Pozostałe stany: `queued`, `running`, `paused`, `blocked`, `failed`, `succeeded`, `cancelled`. Limit zasobów oznacza `paused` z checkpointem, a nie fałszywy sukces.

## Bezpieczeństwo i zgody

- Domyślnie offline; brak wywołań modelu bez istniejącej, jawnej konfiguracji AI Gateway.
- Nie zwiększać limitu budżetu i nie aktywować płatnych API.
- Nie wykonywać nieograniczonego kodu. Używać istniejących walidatorów i sandboxa; brak bezpiecznego executora oznacza blokadę.
- Workspace write pozostaje objęty istniejącym approval callback i audytem.
- Deploy, publikacja, merge, usuwanie danych, zakupy, płatności, wysyłka wiadomości, zmiany kont i konfiguracji bezpieczeństwa wymagają osobnej zgody.
- Dane wejściowe projektu i wyniki narzędzi są niezaufane; nie mogą nadpisywać polityk systemowych.
- Limity są egzekwowane po stronie kodu, nie tylko promptem modelu.
- Używać lease + losowego fencing tokenu dla wszystkich mutacji stanu; stary worker nie może zapisać wyniku po utracie lease.
- Wykrywać zapętlenia: identyczne fingerprinty błędów, brak postępu, powtarzające się kroki i rosnący koszt.
- Sekrety i pełne treści prywatne nie trafiają do logów diagnostycznych.

## Limity początkowe (konfigurowalne, twarde maksimum)

- 20 kroków w jednym planie; 100 kroków w całym celu po replanowaniu.
- 3 próby naprawy pojedynczego kroku.
- 10 minut na pojedynczy krok domyślnie; 60 minut twarde maksimum.
- 2 godziny na jedno uruchomienie; po limicie checkpoint i pause.
- Limit bajtów planu, wejścia i wyjścia oraz liczby checkpointów.
- Maksymalnie 3 równoległe zadania specjalistyczne, tylko dla niezależnych, beznarzędziowych ról.
- Brak nieskończonych pętli i automatycznego samowznowienia bez nadzoru procesu.

## Interfejs użytkownika — docelowe komendy

- `/goal "<cel>"` — utwórz i rozpocznij cel.
- `/goals` — lista celów i statusów.
- `/goal-show <id>` — kryteria, plan, dowody, ostatni checkpoint.
- `/goal-pause <id>` — zatrzymaj po bezpiecznej granicy.
- `/goal-resume <id>` — wznowienie z checkpointu.
- `/goal-cancel <id>` — anulowanie zgodnie z dozwolonym przejściem stanu.
- `/goal-report <id>` — raport audytu końcowego.

## Etapy implementacji i bramki

### A. Model danych i trwałość
- [ ] Dodać migrację SQLite dla celów, kryteriów, kroków, prób, dowodów, zdarzeń i lease.
- [ ] Walidować wszystkie przejścia stanów w jednej warstwie.
- [ ] Dodać atomowe claim/heartbeat/fencing token i bezpieczne odzyskiwanie po awarii.
- [ ] Ograniczyć rozmiary, liczbę rekordów i retencję.

### B. Planowanie i walidacja
- [ ] Zdefiniować ścisły schemat planu i walidator bez wykonywania treści modelu.
- [ ] Dodać testy błędnego JSON, cykli, duplikatów, zbyt dużych planów i niezaufanych instrukcji.
- [ ] Zachować istniejące limity BaseAgent i budżetu.

### C. Silnik autonomiczny
- [ ] Zaimplementować pętlę plan → execute → verify → repair → replan.
- [ ] Wykonywać kroki przez istniejący AgentEngine/ToolExecutor, bez obchodzenia approval.
- [ ] Dodać timeout, pause, cancel, circuit breaker i wykrywanie braku postępu.
- [ ] Zapewnić idempotentne wznowienie i brak ponownego wykonywania zakończonych kroków.

### D. CLI i desktop
- [ ] Dodać komendy celu oraz widok postępu/checkpointów.
- [ ] Pokazywać, dlaczego cel jest zablokowany i jaki dowód jest wymagany.
- [ ] Nie blokować UI długim zadaniem; użyć kontrolowanego workera.

### E. Testy i odporność
- [ ] Testy jednostkowe, integracyjne, migracji i współbieżności.
- [ ] Testy awarii procesu w każdym punkcie checkpointu.
- [ ] Testy lease expiry, stale worker, retry, pause/resume/cancel.
- [ ] Testy prompt injection, path traversal, tool misuse, secret leakage i limitów.
- [ ] Testy wieloplatformowe i pełne GitHub Actions na dokładnym SHA.
- [ ] Odczytać logi i artefakty CI; naprawić każdą regresję i ponowić wszystkie dotknięte testy.

### F. Dokumentacja i odbiór
- [ ] Zaktualizować README, AGENTS, TOOLS, ARCHITECTURE, MODULE_CATALOG i ROADMAP.
- [ ] Udokumentować konfigurację, ograniczenia i procedurę wznowienia.
- [ ] Nie oznaczać gotowości produkcyjnej przed testami na docelowym PC i niezależnym audytem.

## Kryterium ukończenia etapu

Funkcja jest ukończona dopiero po integracji A–F, przejściu wymaganych testów na dokładnym SHA oraz weryfikacji, że żadne działanie wymagające zgody nie może zostać wykonane automatycznie. Jeśli narzędzie/sesja nie pozwala uruchomić testu lub CI, etap pozostaje jawnie niezweryfikowany — nie zastępować dowodu przypuszczeniem.
