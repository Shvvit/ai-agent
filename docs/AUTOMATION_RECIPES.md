# Lokalne automatyzacje CSV

Astra udostępnia deterministyczną receptę `csv_report`, która działa lokalnie i nie wymaga modelu AI, API, shella ani sieci.

## Uruchomienie

1. Umieść plik CSV w katalogu workspace Astry (domyślnie `<katalog danych użytkownika>/workspace/`).
2. Uruchom worker: `py -3.12 -m automation.worker` albo użyj `astra-worker`.
3. W CLI dodaj harmonogram: `/schedule-csv-report 60 dane/sprzedaz.csv raporty/podsumowanie.md region`.
4. Worker wykona raport według harmonogramu i zapisze Markdown w workspace.

Opcjonalne pole `sum_columns` może wskazywać maksymalnie 20 kolumn liczbowych do sumowania. `group_by` jest opcjonalną nazwą kolumny.

## Ograniczenia i bezpieczeństwo

- Źródło i cel muszą być ścieżkami wewnątrz workspace; ścieżki są rozwiązywane przez `resolve_workspace_path`.
- CSV: maksymalnie 10 MiB, 100 kolumn, 100 000 wierszy; grupowanie: maksymalnie 5 000 unikalnych wartości.
- Nie wykonuje formuł, makr, kodu ani poleceń powłoki; nie łączy się z siecią.
- Nieprawidłowe nagłówki, duplikaty, dodatkowe pola i nienumeryczne wartości w kolumnach sumowania kończą zadanie błędem.
- Harmonogram ma semantykę at-least-once; zapis raportu jest atomowy, a zadanie można bezpiecznie ponowić dla tych samych ścieżek.

The worker lazily creates the AI agent only when it claims an `agent_task`; CSV-only schedules do not initialize the agent or model client.
