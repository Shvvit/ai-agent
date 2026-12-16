# Astra AI — aplikacja desktopowa Windows

## Wymagania
- Windows 10/11 64-bit.
- Python 3.12 lub 3.13 z Python Launcher i Tkinter.
- Dostęp do Internetu podczas instalacji pakietu i zależności.

Python 3.14 nie jest obecnie obsługiwany przez ograniczenie `requires-python` projektu.

## Instalacja
1. Pobierz i rozpakuj ZIP gałęzi `work/pc-first-no-model`.
2. Otwórz PowerShell w głównym katalogu rozpakowanego repozytorium.
3. Uruchom:

   `Set-ExecutionPolicy -Scope Process Bypass`

   `./scripts/install-windows.ps1 -CreateDesktopShortcut`

Instalator tworzy prywatne środowisko `.venv` w `%LOCALAPPDATA%\Programs\AstraAI`, instaluje aplikację i dodaje skrót do menu Start. Uprawnienia administratora nie są wymagane. Instalator nie pobiera ani nie uruchamia lokalnych modeli.

## Uruchamianie
Wybierz **Astra AI** z menu Start lub skrót na pulpicie. Aplikacja udostępnia widok agenta, lokalnych zadań, CRM, produktów i stanu systemu. Wysyłanie zadania wymaga skonfigurowanego zdalnego modelu; przy domyślnych ustawieniach aplikacja pozostaje offline i nie wysyła żądań API.

## Odinstalowanie
Z katalogu repozytorium uruchom:

`./scripts/uninstall-windows.ps1`

Odinstalator wymaga wpisania `REMOVE`. Usuwa środowisko aplikacji i utworzone skróty, ale zachowuje workspace, bazę danych, produkty, kopie zapasowe i inne dane.

## Ograniczenia
To jest desktopowy interfejs do istniejących funkcji Astra, a nie deklaracja ukończenia pełnej autonomii, GUI control lub automatyzacji przeglądarki. Nie publikuje stron, nie wysyła ofert i nie wykonuje transakcji.


## Dane lokalne i współdzielone

Aplikacja desktopowa, lokalny storefront/API, CLI i worker korzystają z jednego katalogu danych użytkownika, niezależnego od bieżącego katalogu uruchomienia:
- Windows: `%LOCALAPPDATA%/AstraAI/data`
- macOS: `~/Library/Application Support/AstraAI/data`
- Linux: `$XDG_DATA_HOME/astra-ai` lub `~/.local/share/astra-ai`

Workspace znajduje się domyślnie w podkatalogu `workspace`. Można zmienić lokalizacje przez `ASTRA_DATA_DIR`, `ASTRA_WORKSPACE_DIR` i `ASTRA_ORDER_DB`; wszystkie nadpisania muszą być ścieżkami absolutnymi. Odinstalowanie aplikacji nie usuwa tego katalogu.


## Desktop workspace

The desktop interface includes separate views for Agent, Tasks, Projects, Automations, CRM, Clients, incoming Orders, Products and Settings. Projects are registered in the local SQLite database and each receives a separate directory under the shared workspace at `projects/<uuid>`. The Clients view filters CRM records to the `won` state; it does not create legal invoices or payment records.

The Settings tab displays the resolved per-user data, workspace and order-database paths. Path overrides are configured through environment variables and must be absolute; API credentials are never displayed by the UI.

The desktop Settings tab can start and stop a local storefront preview and open it in the browser. The preview binds only to loopback and is intended for local testing; it is not publicly reachable and is not a production hosting service.


## Import leadów z CSV

W zakładce CRM można zaimportować ręcznie zebrane, publiczne dane firm z pliku CSV. Wymagane kolumny: \`company\`, \`need\`; opcjonalne: \`contact\`, \`source\`, \`source_url\`. Limit pliku to 5 MiB i 500 rekordów. Import pomija duplikaty, odrzuca niepoprawne rekordy i zapisuje je lokalnie. Nie pobiera wskazanych stron, nie scrapuje danych i nie wysyła wiadomości.


## Samodzielny instalator EXE

Gałąź zawiera teraz konfigurację budowania natywnego instalatora Windows:
- PyInstaller pakuje aplikację Tkinter i jej zależności do katalogu aplikacji, bez wymagania instalacji Pythona na komputerze klienta.
- Inno Setup tworzy pojedynczy `AstraAI-Setup.exe`, instalowany per-user w `%LOCALAPPDATA%\\Programs\\AstraAI`, bez uprawnień administratora.
- Skrót menu Start jest tworzony domyślnie; skrót pulpitu jest opcjonalny.
- Dane użytkownika pozostają poza katalogiem instalacji i nie są usuwane przez deinstalator.
- Model API pozostaje wyłączony domyślnie; instalator nie konfiguruje kluczy ani płatnych usług.

Build lokalny (Windows, Python 3.12/3.13, Inno Setup 6):
```powershell
python -m pip install .
./scripts/build-windows-installer.ps1 -Version 0.2.0
```
Wynik: `dist/AstraAI-Setup.exe` oraz plik SHA-256. GitHub Actions buduje ten sam artefakt po przejściu pełnego zestawu testów i udostępnia go jako artefakt workflow przez 14 dni. To nie jest GitHub Release i nie publikuje instalatora publicznie.


### Build status note — 2026-12-16
The first automated packaging attempt exposed an incorrect `SPECPATH` parent calculation. The spec now resolves the repository root from `Path(SPECPATH).resolve().parents[1]`. Do not treat the installer as available until the Windows workflow succeeds and uploads the smoke-tested setup executable.


### Weryfikacja instalatora — dodatkowe zabezpieczenia CI

Workflow Windows weryfikuje sumę SHA-256, wykonuje cichą instalację, uruchamia zainstalowaną aplikację przez krótki test startowy, wykonuje ciche odinstalowanie i sprawdza, czy dane użytkownika poza katalogiem aplikacji pozostały nienaruszone. Nowszy commit anuluje przestarzały build, aby wynik starej wersji nie blokował aktualnej.


### Windows installer compiler invocation fix — 2026-12-16

The first packaging run built `AstraAI.exe` successfully but PowerShell failed when invoking Inno Setup from a drive-letter path containing spaces. The build script now resolves the selected compiler into a scalar path and invokes it with a splatted argument array. The installer remains unverified until the subsequent workflow completes its install, launch, uninstall and data-preservation smoke tests and uploads the artifact.
