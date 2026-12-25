## Product Factory v2 — builder, pipeline i CLI

- `business.delivery_zip` buduje deterministyczne archiwa ZIP schema v2 z manifestem, stałymi metadanymi i limitami rozmiaru.
- Weryfikacja działa in-memory, bez ekstrakcji do workspace; kontroluje allowlistę wpisów, duplikaty nazw, szyfrowanie, typy plików, metody kompresji, rozmiary, współczynnik kompresji, SHA-256 i CRC.
- `BusinessPipeline.create_delivery_package_v2` integruje builder z cyklem produktu. Wymaga stanu po QA, ponownie sprawdza artefakt i automatycznie zbiera ograniczone zasoby z `products/<id>/assets/`.
- `BusinessPipeline.verify_delivery_package_v2` weryfikuje istniejącą paczkę bez jej rozpakowywania.
- CLI udostępnia `/product-package-v2` oraz `/product-package-v2-verify`. API i format v1 pozostają dostępne osobno dla kompatybilności wstecznej.
- Paczka pozostaje lokalnym artefaktem. Nie jest wysyłana, publikowana ani wdrażana automatycznie.


### Granice nazw manifestu w ZIP v2
Główny wpis `manifest.json` jest zarezerwowany bez względu na wielkość liter. Zagnieżdżony zasób, np. `assets/MANIFEST.JSON`, jest odrębną ścieżką i może być pakowany; test integracyjny potwierdza jego zachowanie i poprawną weryfikację archiwum.

### ZIP v2 — semantyka pustych i zagnieżdżonych assets
Pusty katalog `products/<id>/assets/` nie dodaje wpisów do archiwum; paczka nadal zawiera zatwierdzony `index.html` i manifest. Zagnieżdżone pliki są pakowane pod ścieżką względną względem katalogu produktu (np. `assets/css/site.css`) bez spłaszczania nazw.


### Bezpieczny podgląd assets produktu
`BusinessPipeline.list_product_assets` udostępnia posortowane metadane plików w `products/<id>/assets/` (ścieżka względna, rozmiar i SHA-256), bez wykonywania ani ujawniania treści. Operacja sprawdza UUID i istnienie produktu, odrzuca symlinki oraz pliki specjalne i stosuje limity 128 plików, 2 MiB na plik i 8 MiB łącznie. CLI udostępnia `/product-assets <id>`.


### Snapshot zasobów podczas budowania ZIP v2
Builder pipeline odczytuje ograniczone pliki assets do pamięci, a następnie tworzy archiwum z przechwyconych bajtów. Zmiana pliku źródłowego po tym odczycie nie modyfikuje zawartości bieżącej paczki; test regresji sprawdza ten kontrakt i końcową weryfikację manifestu.


### Granice automatycznego zbierania assets
Pipeline przechwytuje zawartość zwykłych plików do ograniczonego snapshotu przed budową ZIP v2. Testy graniczne obejmują 2 MiB na plik, 8 MiB łącznie (razem z zatwierdzonym HTML), 128 plików, zagnieżdżone symlinki, kolizje ścieżek ignorujące wielkość liter i pliki specjalne. Weryfikacja archiwum pozostaje in-memory i nie rozpakowuje danych do workspace.


### Kolizje nazw automatycznie zbieranych assets
Pipeline ZIP v2 oraz podgląd assets odrzucają ścieżki względne, których postać po `casefold()` jest identyczna. Zapobiega to niejednoznacznym paczkom na systemach plików i platformach o różnej semantyce wielkości liter. Gdy system plików sam nie pozwala utworzyć dwóch takich nazw, test platformowy pomija wyłącznie ten niemożliwy scenariusz.


## Ograniczona równoległa orkiestracja agentów

- `AgentManager.run_parallel` wykonuje maksymalnie trzy różne role specjalistyczne w osobnych wątkach i zwraca wyniki w kolejności wejściowej.
- Równolegle mogą działać wyłącznie niezależne instancje `BaseAgent` z pustym rejestrem narzędzi. Role `general` i `planner`, współdzielone instancje i agenci z narzędziami są odrzucani przed uruchomieniem.
- Każda rola zachowuje własną historię rozmowy; model i budżet dostawcy są współdzielone. Wymagany jest aktywny AI Gateway, który pozostaje wyłączony domyślnie.
- `AgentOrchestrator.run` zachowuje tryb sekwencyjny. `run_parallel` udostępnia tryb równoległy, a CLI ma osobną komendę `/orchestrate-parallel`.
- Zadanie ma limit 256 KiB, każda odpowiedź 1 MiB, liczba ról wynosi 1–3, a łączny wynik jest ograniczony. Błędy dostawcy są zamieniane na stabilny kod błędu bez ujawniania treści odpowiedzi.
