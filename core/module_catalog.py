from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal


ModuleStatus = Literal["ready_local", "partial", "disabled", "planned"]


@dataclass(frozen=True, slots=True)
class ModuleDefinition:
    """Truthful inventory entry for one Astra product area.

    This catalog is descriptive only: it does not activate plugins, start
    workers, enable network access, or change feature flags.
    """

    key: str
    name: str
    status: ModuleStatus
    summary: str
    current_capabilities: tuple[str, ...]
    known_gaps: tuple[str, ...]
    dependencies: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        value = asdict(self)
        value["current_capabilities"] = list(self.current_capabilities)
        value["known_gaps"] = list(self.known_gaps)
        value["dependencies"] = list(self.dependencies)
        return value


_MODULES: tuple[ModuleDefinition, ...] = (
    ModuleDefinition(
        key="core", name="Astra Core", status="ready_local",
        summary="Lokalny rdzeń zadań, polityk, diagnostyki, obsługi błędów i zdarzeń procesowych z opcjonalną historią SQLite.",
        current_capabilities=("silnik zadań i odzyskiwanie przerwanych zadań", "lokalny stan zadań SQLite", "podstawowa diagnostyka zasobów", "polityki i obsługa błędów", "ograniczona pamięciowo magistrala zdarzeń synchronicznych", "opcjonalny ograniczony dziennik zdarzeń SQLite z odtwarzaniem historii"),
        known_gaps=("brak jednego centralnego, wersjonowanego kontraktu wszystkich modułów", "brak trwałego rejestru stanu modułów", "dziennik zapisuje historię, ale nie jest kolejką i nie gwarantuje dostawy co najmniej raz"),
    ),
    ModuleDefinition(
        key="ai_gateway", name="AI Gateway", status="disabled",
        summary="Adapter zdalnego modelu i kontrola budżetu; połączenia AI pozostają domyślnie wyłączone.",
        current_capabilities=("klient zdalnego API", "rejestr modeli i konfiguracja", "rezerwacja oraz rozliczanie limitu kosztów"),
        known_gaps=("brak aktywnego dostawcy i kluczy API", "brak potwierdzonego limitu po stronie dostawcy", "brak testu end-to-end z rzeczywistym kontem"),
        dependencies=("core", "security"),
    ),
    ModuleDefinition(
        key="memory", name="Pamięć i wiedza", status="partial",
        summary="Działa jawna pamięć sesji w RAM i pamięć projektowa w lokalnym SQLite z deterministycznym wyszukiwaniem.",
        current_capabilities=("pamięć sesji ograniczona liczbą sesji i wiadomości", "pamięć projektowa w istniejącej bazie SQLite", "wyszukiwanie tekstowe z deterministycznym rankingiem", "jawne usuwanie wpisów i walidacja rozmiarów", "konfigurowalna polityka retencji TTL domyślnego i per rodzaj wpisu"),
        known_gaps=("brak automatycznego zapisu rozmów — zapis jest wyłącznie jawny", "brak cyklicznego workera sprzątającego wygasłe wpisy; retencja wymaga jawnej konfiguracji operatora", "embeddingi i inference pozostają wyłączone"),
        dependencies=("core",),
    ),
    ModuleDefinition(
        key="agents", name="Agenci i narzędzia", status="partial",
        summary="Działa rejestr AgentManager, BaseAgent i Planner; siedem ról specjalistycznych można aktywować po konfiguracji AI Gateway, a orkiestracja obsługuje tryb sekwencyjny i ograniczony równoległy.",
        current_capabilities=("rejestr agentów z walidacją i stanami ready/disabled/planned", "włączanie/wyłączanie z blokadą niezkonfigurowanego AI Gateway", "siedem aktywowalnych ról specjalistycznych", "sekwencyjna i ograniczona równoległa orkiestracja do trzech agentów bez narzędzi", "lokalna historia uruchomień orkiestracji w SQLite", "bezpieczne ponowienie przerwanych zadań dla ról bez narzędzi workspace", "wspólny rejestr pięciu narzędzi agenta"),
        known_gaps=("definicje i aktywacja agentów pozostają procesowe", "brak checkpointów poszczególnych kroków i automatycznej idempotencji zewnętrznych skutków", "brak niezależnych konfiguracji modeli i budżetów per rola"),
        dependencies=("core", "memory", "ai_gateway", "security"),
    ),
    ModuleDefinition(
        key="product_factory", name="Fabryka produktów", status="partial",
        summary="Lokalny pipeline produktów generuje deterministyczne statyczne aplikacje wielosekcyjne z walidowanego manifestu oraz paczki przekazania.",
        current_capabilities=("pipeline projektów i produktów", "deterministyczny generator statycznych aplikacji z 1–8 widokami i walidowanym manifestem", "bezpieczne renderowanie tekstu i nawigacji bez wykonywalnego HTML/JavaScript użytkownika", "kontrola jakości statycznego HTML", "manifest integralności aplikacji i paczki ZIP v2", "bezpieczny podgląd metadanych assets z limitami i kontrolą symlinków"),
        known_gaps=("brak dynamicznego backendu, bazy danych aplikacji i sklepów", "brak katalogu gotowych integracji i płatności sklepowych", "brak automatycznego browser E2E i ręcznego odbioru responsywności", "wdrożenie wymaga ręcznego zatwierdzenia"),
        dependencies=("agents", "security"),
    ),
    ModuleDefinition(
        key="crm", name="CRM", status="partial",
        summary="Lokalny CRM obejmuje leady, aktywności, szkice ofert i append-only rejestr decyzji oraz rewizji zakresu.",
        current_capabilities=("rejestr leadów i historia aktywności", "ocena kompletności danych", "zadania sprzedażowe i szkice propozycji", "jawne potwierdzenie lokalnej decyzji APPROVE/REJECT", "SHA-256 migawki oferty i zakresu z weryfikacją integralności", "append-only historia rewizji zatwierdzonego zakresu"),
        known_gaps=("brak umów i podpisów elektronicznych klienta", "brak potwierdzonej zewnętrznej akceptacji klienta", "brak automatycznej komunikacji z klientami", "brak zewnętrznej synchronizacji CRM"),
        dependencies=("core",),
    ),
    ModuleDefinition(
        key="finance", name="Centrum finansowe", status="partial",
        summary="Lokalny rejestr i plan podziału zysku nie są rachunkiem bankowym ani portfelem płatniczym.",
        current_capabilities=("księga ręcznie potwierdzonych przychodów i kosztów", "podgląd podziału skarbonki", "PayPal Sandbox OAuth i idempotentne tworzenie zamówień", "weryfikacja webhooków przez oficjalne API PayPal", "idempotentne rozliczenie capture w PostgreSQL"),
        known_gaps=("brak skonfigurowanego konta i zewnętrznego testu PayPal Sandbox", "brak aktywnych płatności live", "brak pełnego uzgadniania opłat, zwrotów, sporów i wypłat", "brak automatycznych transferów środków"),
        dependencies=("core", "security"),
    ),
    ModuleDefinition(
        key="infrastructure", name="Infrastruktura", status="partial",
        summary="Istnieją narzędzia lokalne i konfiguracje usług, ale nie ma potwierdzonego kompletnego środowiska produkcyjnego.",
        current_capabilities=("konfiguracja usług i zmiennych środowiskowych", "lokalne kopie zapasowe i procedury odtwarzania", "pliki konfiguracyjne hostingu"),
        known_gaps=("brak potwierdzonego live backendu i pełnego monitoringu", "brak przećwiczonego odtworzenia produkcyjnej bazy", "brak gwarantowanej dostępności 24/7"),
        dependencies=("core", "security"),
    ),
    ModuleDefinition(
        key="security", name="Security Center", status="partial",
        summary="Dostępne są lokalne zabezpieczenia i ograniczony sandbox; pokrycie platform i testów adversarialnych jest niepełne.",
        current_capabilities=("zatwierdzenia jednorazowe i kontrola ścieżek", "łańcuch audytu z weryfikacją integralności", "limity i izolacja wykonania na wspieranym Linux"),
        known_gaps=("brak równoważnego sandboxa OS dla Windows i macOS", "brak pełnego centralnego panelu zdarzeń i reakcji", "wymagane dalsze testy adversarialne i odzyskiwania"),
        dependencies=("core",),
    ),
    ModuleDefinition(
        key="automation", name="Automation Center", status="partial",
        summary="Lokalny harmonogram i worker obsługują ograniczone, zarejestrowane zadania.",
        current_capabilities=("trwały harmonogram SQLite", "dzierżawy, retry i odzyskiwanie zadań", "jawnie zarejestrowane handlery", "podgląd metadanych zadań bez ujawniania payloadu", "wstrzymywanie i wznawianie harmonogramów", "bezpieczna zmiana interwału z blokadą aktywnej dzierżawy", "usuwanie wyłącznie wstrzymanych i nieaktywnych zadań", "jawna obsługa dead-letter i retry"),
        known_gaps=("brak pełnego edytora wieloetapowych workflow", "brak niezawodnych kanałów powiadomień zewnętrznych", "skutki uboczne handlerów wymagają idempotencji"),
        dependencies=("core", "security"),
    ),
    ModuleDefinition(
        key="analytics", name="Analytics", status="partial",
        summary="Dostępne są wybrane raporty biznesowe, budżetowe i zasobowe.",
        current_capabilities=("raport sprzedaży i kompletności leadów", "ewidencja budżetu modeli", "lokalny pomiar CPU, RAM i dysku", "lokalny snapshot łączący CRM, projekty, produkty, księgę i podgląd podziału zysku", "jawnie zapisywana historia zagregowanych KPI w SQLite z retencją i bez PII", "miesięczne trendy i różnice zagregowanych KPI bez danych klientów"),
        known_gaps=("brak pełnej atrybucji rentowności end-to-end", "brak wykresów trendów KPI w panelu"),
        dependencies=("crm", "finance", "automation"),
    ),
    ModuleDefinition(
        key="cloud", name="Astra Cloud i panel", status="partial",
        summary="Kod API, panelu i obsługi zgłoszeń istnieje, ale dostępność backendu i pełny proces klienta wymagają osobnej weryfikacji wdrożenia.",
        current_capabilities=("kod API i panelu administratora", "walidacja zgłoszeń i kontrola dostępu", "integracja PostgreSQL w testach"),
        known_gaps=("brak potwierdzonego wdrożenia backendu produkcyjnego", "brak pełnego testu przeglądarkowego end-to-end", "brak gotowości prawnej do przyjmowania prawdziwych danych klientów"),
        dependencies=("core", "crm", "finance", "security"),
    ),
    ModuleDefinition(
        key="installation", name="Instalacja PC-first i aktualizacje", status="partial",
        summary="Istnieją CLI, aplikacja desktopowa i instalatory, ale odbiór na fizycznym komputerze użytkownika nie został potwierdzony.",
        current_capabilities=("pakiet CLI i desktop", "skrypty instalacji i deinstalacji", "testy kompatybilności w CI"),
        known_gaps=("brak testu akceptacyjnego na komputerze użytkownika", "brak kompletnego, podpisanego kanału aktualizacji i migracji"),
        dependencies=("core", "security"),
    ),
    ModuleDefinition(
        key="devex", name="Knowledge i Developer Experience", status="partial",
        summary="Repozytorium ma testy, CI i dokumentację, ale roadmapa i część modułów szkieletowych wymagają uporządkowania.",
        current_capabilities=("GitHub Actions dla testów i kompatybilności", "dokumentacja architektury, instalacji i bezpieczeństwa", "rejestr stanu projektu i changelog"),
        known_gaps=("brak automatycznego raportu pokrycia i macierzy gotowości", "część historycznych wpisów stanu wymaga dalszego porządkowania", "brak automatycznego audytu driftu dokumentacji względem kodu"),
        dependencies=("core", "security", "automation"),
    ),
)


class ModuleCatalog:
    """Immutable, validated catalog of Astra's 14 product areas."""

    def __init__(self, modules: tuple[ModuleDefinition, ...] = _MODULES) -> None:
        if not isinstance(modules, tuple) or not modules:
            raise ValueError("Katalog modułów musi być niepustą krotką.")
        by_key: dict[str, ModuleDefinition] = {}
        for module in modules:
            if not isinstance(module, ModuleDefinition):
                raise TypeError("Każdy wpis katalogu musi być ModuleDefinition.")
            if not module.key or module.key in by_key:
                raise ValueError("Klucze modułów muszą być niepuste i unikalne.")
            if module.status not in {"ready_local", "partial", "disabled", "planned"}:
                raise ValueError(f"Nieprawidłowy status modułu: {module.status}")
            by_key[module.key] = module
        for module in modules:
            missing = set(module.dependencies) - by_key.keys()
            if missing:
                raise ValueError(f"Moduł {module.key} ma nieznane zależności: {sorted(missing)}")
            if module.key in module.dependencies:
                raise ValueError(f"Moduł {module.key} nie może zależeć od samego siebie.")
        self._validate_acyclic(by_key)
        self._modules = by_key
        self._ordered = modules

    @staticmethod
    def _validate_acyclic(modules: dict[str, ModuleDefinition]) -> None:
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(key: str) -> None:
            if key in visiting:
                raise ValueError(f"Wykryto cykl zależności modułów przy: {key}")
            if key in visited:
                return
            visiting.add(key)
            for dependency in modules[key].dependencies:
                visit(dependency)
            visiting.remove(key)
            visited.add(key)

        for key in modules:
            visit(key)

    def list_modules(self) -> tuple[ModuleDefinition, ...]:
        return self._ordered

    def get(self, key: str) -> ModuleDefinition:
        if not isinstance(key, str):
            raise TypeError("Klucz modułu musi być tekstem.")
        try:
            return self._modules[key]
        except KeyError:
            raise KeyError(f"Nieznany moduł Astra: {key}") from None

    def readiness_summary(self) -> dict[str, int | float]:
        counts = {status: 0 for status in ("ready_local", "partial", "disabled", "planned")}
        for module in self._ordered:
            counts[module.status] += 1
        total = len(self._ordered)
        return {"total": total, **counts, "fully_ready_percent": round(counts["ready_local"] * 100 / total, 1)}

    def to_dict(self) -> dict[str, object]:
        return {"summary": self.readiness_summary(), "modules": [module.to_dict() for module in self._ordered]}


DEFAULT_MODULE_CATALOG = ModuleCatalog()
