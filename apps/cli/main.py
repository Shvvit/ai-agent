from __future__ import annotations

import json
import os
from pathlib import Path

from agents.base import BaseAgent, ModelNotConfiguredError
from agents.manager import AgentManager
from agents.orchestrator import AgentOrchestrationError, AgentOrchestrator
from agents.run_store import AgentRunStore
from config.model_config import ModelConfig
from core.engine import AgentEngine
from core.error_handler import ErrorHandler
from memory.manager import MemoryManager
from core.paths import get_data_dir, get_workspace_dir, get_order_db_path
from storage.task_store import TaskStore
from core.health import collect_health
from core.module_catalog import DEFAULT_MODULE_CATALOG
from core.logging_config import configure_logging
from automation.scheduler import PersistentScheduler
from business.pipeline import BusinessPipeline
from business.analytics import LocalAnalytics
from business.analytics_history import AnalyticsHistoryStore
from business.projects import ProjectStore
from business.proposals import ProposalManager
from business.treasury import TreasuryStore
from business.sales import build_sales_overview, rank_leads
from storage.finance_store import FinanceStore
from models.budget import BudgetLedger
from security.audit import AuditLog
from security.approval import ApprovalManager
from tools.managed_executor import ManagedExecutor
from tools.managed_computer import ManagedComputer
from tools.path_security import resolve_workspace_path
from tools.file_manager import FileManager
from tools.tool_executor import ToolExecutor
from storage.backup import create_backup, create_directory_backup
from datetime import datetime, timezone
from security.execution_gate import ExecutionGateError




def _safe_cli_error(error: BaseException) -> str:
    """Return a stable public error summary without raw paths or secret-bearing details."""
    info = ErrorHandler.classify(error)
    return f"{info.exception_type}: {info.message}"


def _handle_memory_command(task: str, memory: MemoryManager, audit: AuditLog | None = None) -> list[str]:
    """Handle explicit local memory operations; never inject memory into model prompts."""
    if task == "/memory-projects":
        projects = memory.list_projects(limit=100)
        return [f"{item.id} | {item.name} | {item.root}" for item in projects] or ["Brak projektów pamięci."]
    if task.startswith("/memory-project-create "):
        parts = task[len("/memory-project-create "):].split("|", 1)
        if len(parts) != 2 or not all(part.strip() for part in parts):
            raise ValueError("Użycie: /memory-project-create nazwa | istniejący-katalog")
        if audit is not None:
            audit.append("memory.project.create_requested", details={})
        project = memory.create_project(parts[0].strip(), parts[1].strip())
        return [f"Utworzono lokalny projekt pamięci: {project.id} | {project.name}"]
    if task.startswith("/memory-add "):
        parts = task[len("/memory-add "):].split("|", 3)
        if len(parts) != 4 or not all(part.strip() for part in parts):
            raise ValueError("Użycie: /memory-add project_id | kind | ttl_seconds/none | treść")
        ttl_text = parts[2].strip().lower()
        ttl = None if ttl_text in {"none", "bezterminowo"} else int(ttl_text)
        if audit is not None:
            audit.append("memory.project_entry.create_requested", details={
                "project_id": parts[0].strip(), "kind": parts[1].strip(), "ttl_seconds": ttl,
            })
        item = memory.remember_project(parts[0].strip(), parts[3].strip(), kind=parts[1].strip(), ttl_seconds=ttl)
        return [f"Zapisano lokalny wpis pamięci: {item.id} | {item.kind}"]
    if task.startswith("/memory-search "):
        parts = task[len("/memory-search "):].split("|", 1)
        if len(parts) != 2 or not all(part.strip() for part in parts):
            raise ValueError("Użycie: /memory-search project_id | zapytanie")
        if audit is not None:
            audit.append("memory.project.search_requested", details={
                "project_id": parts[0].strip(), "query_length": len(parts[1].strip()),
            })
        items = memory.search_project(parts[0].strip(), parts[1].strip(), limit=20)
        return [f"{item.id} | {item.kind} | {item.content}" for item in items] or ["Brak dopasowań."]
    if task.startswith("/memory-forget "):
        parts = task[len("/memory-forget "):].split("|", 1)
        if len(parts) != 2 or not all(part.strip() for part in parts):
            raise ValueError("Użycie: /memory-forget project_id | memory_id")
        if audit is not None:
            audit.append("memory.project_entry.delete_requested", details={
                "project_id": parts[0].strip(), "memory_id": parts[1].strip(),
            })
        removed = memory.forget_project(parts[0].strip(), parts[1].strip())
        return ["Usunięto wpis pamięci." if removed else "Nie znaleziono wpisu w tym projekcie."]
    if task == "/memory-purge":
        if audit is not None:
            audit.append("memory.expired_purge_requested", details={})
        purged = memory.purge_expired_memory()
        return [f"Usunięto wygasłe wpisy pamięci: {purged}."]
    if task.startswith("/memory-session-add "):
        parts = task[len("/memory-session-add "):].split("|", 2)
        if len(parts) != 3 or not all(part.strip() for part in parts):
            raise ValueError("Użycie: /memory-session-add session_id | user/assistant/system | treść")
        if audit is not None:
            audit.append("memory.session_message.add_requested", details={
                "role": parts[1].strip(), "content_length": len(parts[2].strip()),
            })
        memory.add_session_message(parts[0].strip(), parts[1].strip(), parts[2].strip())
        return ["Dodano wiadomość do efemerycznej pamięci sesji."]
    if task.startswith("/memory-session-show "):
        session_id = task[len("/memory-session-show "):].strip()
        if not session_id:
            raise ValueError("Użycie: /memory-session-show session_id")
        items = memory.get_session_messages(session_id, limit=100)
        return [f"{item.role} | {item.content}" for item in items] or ["Brak wiadomości w sesji."]
    if task.startswith("/memory-session-clear "):
        session_id = task[len("/memory-session-clear "):].strip()
        if not session_id:
            raise ValueError("Użycie: /memory-session-clear session_id")
        if audit is not None:
            audit.append("memory.session.clear_requested", details={})
        cleared = memory.clear_session(session_id)
        return ["Wyczyszczono pamięć sesji." if cleared else "Sesja nie istnieje."]
    raise ValueError("Nieznana komenda pamięci.")

def _print_status() -> None:
    config = ModelConfig.from_env()
    key_present = bool(os.getenv("OPENROUTER_API_KEY", "").strip() or os.getenv("AI_API_KEY", "").strip())
    print("\nAstra AI — status")
    print(f"Tryb modelu: {'zdalny' if os.getenv('AI_ENABLED','false').lower() in {'1','true','yes'} else 'offline'}")
    print(f"Provider: {config.provider} | model: {config.model or 'nie wybrano'}")
    print(f"Klucz API: {'ustawiony' if key_present else 'brak'}")
    print(f"Workspace: {get_workspace_dir()}")


def _print_modules() -> None:
    summary = DEFAULT_MODULE_CATALOG.readiness_summary()
    print(
        f"Moduły Astra: {summary['total']} | lokalnie gotowe: {summary['ready_local']} "
        f"| częściowe: {summary['partial']} | wyłączone: {summary['disabled']} "
        f"| planowane: {summary['planned']}"
    )
    labels = {
        "ready_local": "LOKALNIE GOTOWY",
        "partial": "CZĘŚCIOWY",
        "disabled": "WYŁĄCZONY",
        "planned": "PLANOWANY",
    }
    for module in DEFAULT_MODULE_CATALOG.list_modules():
        print(f"{labels[module.status]:16} | {module.name} — {module.summary}")


def _unique_json_object(pairs):
    """Reject duplicate object keys instead of silently accepting the last value."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Manifest JSON zawiera powtórzone pole.")
        result[key] = value
    return result


def _build_product_application(business, workspace: Path, product_id: str, manifest_path: str, audit) -> str:
    """Load a bounded local manifest and build a static application without network access."""
    manager = FileManager(workspace, max_file_bytes=64 * 1024)
    try:
        specification = json.loads(manager.read_file(manifest_path), object_pairs_hook=_unique_json_object)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Manifest JSON jest nieprawidłowy lub zbyt głęboko zagnieżdżony.") from exc
    artifact = business.build_static_application(product_id, specification)
    audit.append("business.static_application_generated", details={
        "product_id": product_id,
        "artifact": artifact,
    })
    return artifact


def main() -> None:
    print("=" * 48)
    print("ASTRA AI — lokalny agent")
    print("Komendy: /help, /status, /health, /modules, /agents, /agent-enable, /agent-disable, /orchestrate, /orchestrate-parallel, /orchestrations, /orchestration-resume, /execution-stop, /execution-resume, /tasks, /budget, /audit, /backup, /jobs, /job-show, /job-pause, /job-resume, /job-reschedule, /job-cancel, /dead-letters, /job-retry, /leads, /lead-history, /lead-tasks, /lead-task-add, /lead-task-update, /products, /product-advance, /product-package, /product-package-verify, /product-package-v2, /product-package-v2-verify, /product-assets, /product-application, /lead-update, /sales, /analytics, /analytics-history, /analytics-trend, /schedule, /schedule-csv-report, /processes, /process-stop, /memory-projects, /memory-project-create, /memory-add, /memory-search, /memory-forget, /memory-purge, /memory-session-add, /memory-session-show, /memory-session-clear, /exit")
    print("=" * 48)
    logger = configure_logging()
    data_dir = get_data_dir()
    workspace = get_workspace_dir()
    database = data_dir / "astra.db"
    audit = AuditLog(database)
    engine = AgentEngine(agent=BaseAgent(tools=ToolExecutor(FileManager(workspace))), task_store=TaskStore(database), audit=audit)
    agent_manager = AgentManager(engine.agent)
    memory = MemoryManager(database)
    agent_run_store = AgentRunStore(database)
    scheduler = PersistentScheduler(database)
    business = BusinessPipeline(database, workspace=workspace)
    proposals = ProposalManager(database, workspace=workspace)
    finance = FinanceStore(database)
    treasury = TreasuryStore(database)
    projects = ProjectStore(database, workspace=workspace)
    analytics = LocalAnalytics(pipeline=business, projects=projects, finance=finance, treasury=treasury)
    analytics_history = AnalyticsHistoryStore(database)
    budget = BudgetLedger(database, monthly_limit_pln=os.getenv("AI_MONTHLY_BUDGET_PLN", "30"))
    approvals = ApprovalManager()
    managed_executor = ManagedExecutor(workspace, approval_check=approvals.consume)
    managed_computer = ManagedComputer(approval_check=approvals.consume)
    handlers = {"agent_task": lambda payload: engine.run(payload["task"])}
    while True:
        try:
            try:
                scheduler.run_due(handlers, limit=5)
            except ExecutionGateError:
                pass
            task = input("\nTy > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nZamykanie Astra AI.")
            break
        if not task:
            continue
        command = task.lower()
        if command in {"/exit", "/quit"}:
            break
        elif command == "/help":
            print("/status /health /modules /agents /agent-enable <key> /agent-disable <key>")
            print("/orchestrate <rola1,rola2> | <zadanie> — sekwencyjna praca do 3 aktywnych ról")
            print("/orchestrate-parallel <rola1,rola2> | <zadanie> — równoległa analiza do 3 niezależnych, beznarzędziowych specjalistów")
            print("/orchestrations — lista lokalnie zapisanych uruchomień orkiestracji")
            print("/orchestration-resume <id> — ponów przerwaną/nieudaną orkiestrację bez narzędzi workspace")
            print("/execution-stop /execution-resume /tasks /budget /audit /backup /jobs /job-show <id> /job-pause <id> /job-resume <id> /job-reschedule <id> <minuty> /job-cancel <id> /leads /products /processes /process-stop <pid>")
            print("/product-advance <id> | <notatki_QA> — zmiana stanu; dostarczenie wymaga potwierdzenia DELIVER")
            print("/product-package <id> — przygotuj ZIP v1; /product-package-verify <id> — sprawdź v1")
            print("/product-package-v2 <id> — przygotuj ZIP v2; /product-package-v2-verify <id> — sprawdź v2")
            print("/product-assets <id> — pokaż bezpieczną listę zasobów produktu i ich sumy SHA-256")
            print("/product-application <id> | <manifest.json> — wygeneruj lokalną aplikację statyczną z manifestu w workspace")
            print("/lead-update <id> | <status> | <notatki>")
            print("/lead-tasks <lead_id> | /lead-task-add <lead_id> | <tytuł> | <termin ISO 8601 lub pusty> | <opis>")
            print("/lead-task-update <task_id> | <open, done lub cancelled>")
            print("/schedule <minuty> <zadanie> | /schedule-csv-report <minuty> <plik.csv> <raport.md> [kolumna_grupowania] | /lead-add <firma> | <potrzeba>")
            print("/product-new <nazwa> | <opis> | /product-build <id> | <nagłówek> | <treść>")
            print("/run-python <plik.py> — wykonanie wyłącznie po potwierdzeniu, w sandboxie Linux")
            print("/proposal-new <lead_id> | <tytuł> | <zakres> | <rezultaty> | <cena_grosze> | <waluta>")
            print("/proposals [limit] [offset] | /proposal-read <id> | /proposal-decide <id> | approve/reject")
            print("/proposal-revise <id> | <title> | <scope> | <deliverables> | <price_minor> | <currency> | <change_summary>")
            print("/proposal-history <id> — sprawdź migawkę decyzji i historię rewizji zakresu")
            print("/finance-add income|expense | kwota_PLN | kategoria | opis")
            print("/treasury — podgląd miesięcznego zysku i podziału; /treasury-split właściciel,rezerwa,rozwój,operacje (procenty)")
            print("/treasury-allocate — zapisuje jednorazowy podział miesiąca po wpisaniu ALLOCATE")
            print("/sales — lokalny raport sprzedaży i lista leadów według kompletności danych")
            print("/analytics [YYYY-MM] — zapisz lokalny, zagregowany snapshot KPI; /analytics-history [limit] — historia KPI; /analytics-trend [limit] — miesięczne zmiany KPI")
            print("/clear /exit")
        elif command == "/status":
            _print_status()
        elif command == "/agents":
            for agent in agent_manager.list_agents():
                print(f"{agent.key} | {agent.status} | {agent.name} | {agent.description}")
        elif command.startswith("/agent-enable "):
            try:
                key = task[len("/agent-enable "):].strip()
                info = agent_manager.enable(key)
                print(f"Włączono rolę {info.key}. Używa skonfigurowanego wspólnego modelu; nie dodano nowego dostawcy.")
            except Exception as exc:
                print(f"Nie można włączyć roli: {_safe_cli_error(exc)}")
        elif command.startswith("/agent-disable "):
            try:
                key = task[len("/agent-disable "):].strip()
                info = agent_manager.disable(key)
                print(f"Wyłączono rolę {info.key}.")
            except Exception as exc:
                print(f"Nie można wyłączyć roli: {_safe_cli_error(exc)}")
        elif command == "/orchestrations":
            try:
                for run in agent_run_store.list_runs():
                    print(f"{run['id']} | {run['status']} | {run['mode']} | {','.join(run['roles'])} | {run['created_at']}")
            except Exception as exc:
                print(f"Nie można odczytać historii orkiestracji: {_safe_cli_error(exc)}")
        elif command.startswith("/orchestration-resume "):
            try:
                run_id = task[len("/orchestration-resume "):].strip()
                result = AgentOrchestrator(agent_manager, agent_run_store).resume(run_id)
                print(result.output)
                print(f"Uruchomienie wznowione: {result.run_id}")
            except (AgentOrchestrationError, ValueError, KeyError, TypeError) as exc:
                print(f"Nie można wznowić orkiestracji: {type(exc).__name__}: {exc}")
        elif command.startswith("/orchestrate-parallel "):
            try:
                parts = task[len("/orchestrate-parallel "):].split("|", 1)
                if len(parts) != 2:
                    raise ValueError("Użycie: /orchestrate-parallel analityk,recenzent | zadanie")
                roles = tuple(item.strip() for item in parts[0].split(",") if item.strip())
                result = AgentOrchestrator(agent_manager, agent_run_store).run_parallel(parts[1].strip(), roles)
                print(result.output)
                print(f"Uruchomienie zapisane lokalnie: {result.run_id}")
            except (AgentOrchestrationError, ValueError, KeyError, TypeError) as exc:
                print(f"Równoległa orkiestracja nie została wykonana: {type(exc).__name__}: {exc}")
        elif command.startswith("/orchestrate "):
            try:
                parts = task[len("/orchestrate "):].split("|", 1)
                if len(parts) != 2:
                    raise ValueError("Użycie: /orchestrate analityk,recenzent | zadanie")
                roles = tuple(item.strip() for item in parts[0].split(",") if item.strip())
                result = AgentOrchestrator(agent_manager, agent_run_store).run(parts[1].strip(), roles)
                print(result.output)
                print(f"Uruchomienie zapisane lokalnie: {result.run_id}")
            except (AgentOrchestrationError, ValueError, KeyError, TypeError) as exc:
                print(f"Orkiestracja nie została wykonana: {type(exc).__name__}: {exc}")
        elif command == "/execution-stop":
            if engine.execution_gate is None:
                print("Brama wykonywania jest niedostępna.")
            else:
                engine.execution_gate.set_enabled(False)
                print("Wstrzymano przyjmowanie nowych zadań agenta i automatyzacji. Zadania już wykonywane nie są przerywane.")
        elif command == "/execution-resume":
            confirmation = input("Wznowić zadania agenta i automatyzacje? Wpisz dokładnie RESUME: ")
            if confirmation == "RESUME" and engine.execution_gate is not None:
                engine.execution_gate.set_enabled(True)
                print("Wznowiono przyjmowanie nowych zadań.")
            else:
                print("Anulowano. Wstrzymanie pozostaje aktywne.")
        elif command == "/health":
            h = collect_health()
            print(f"CPU {h.cpu_percent:.1f}% | RAM {h.memory_percent:.1f}% | dysk {h.disk_percent:.1f}%")
        elif command == "/modules":
            _print_modules()
        elif command.startswith("/memory"):
            try:
                for message in _handle_memory_command(task, memory, audit):
                    print(message)
            except (ValueError, TypeError, PermissionError, KeyError) as exc:
                print(f"Operacja pamięci nie powiodła się: {_safe_cli_error(exc)}")
        elif command == "/processes":
            try:
                for proc in managed_computer.list_processes(limit=50):
                    print(f"{proc.pid} | {proc.name} | RAM {proc.memory_percent:.1f}%")
            except (PermissionError, RuntimeError, ValueError) as exc:
                print(f"Nie można bezpiecznie odczytać procesów: {type(exc).__name__}: {exc}")
        elif command.startswith("/process-stop "):
            try:
                pid = int(task[len("/process-stop "):].strip())
                process = managed_computer.get_process(pid)
                confirmation = input(
                    f"Zakończyć proces {process.name} (PID {process.pid})? Wpisz dokładnie STOP: "
                )
                if confirmation != "STOP":
                    print("Anulowano. Proces nie został zakończony.")
                    continue
                approval = approvals.issue(f"terminate_process:{process.pid}:{process.create_time:.6f}")
                audit.append("computer.process_termination_approved", details={"pid": process.pid, "name": process.name})
                result = managed_computer.terminate_process(process.pid, process.create_time, approval.token)
                audit.append("computer.process_termination_result", details={"pid": process.pid, "terminated": result.terminated})
                print(result.message)
            except (ValueError, RuntimeError, PermissionError) as exc:
                print(f"Nie można zakończyć procesu: {type(exc).__name__}: {exc}")
        elif command == "/tasks":
            for item in engine.task_store.list_tasks(limit=10):
                print(f"{item.status.upper()} | {item.title}")
        elif command.startswith("/finance-add "):
            try:
                parts = task[len("/finance-add "):].split("|", 3)
                if len(parts) != 4:
                    raise ValueError("Użyj: /finance-add income|expense | kwota | kategoria | opis")
                kind, amount, category, description = (part.strip() for part in parts)
                entry = finance.add_entry(kind, amount, "PLN", category, description)
                audit.append("finance.entry_recorded", details={"entry_id": entry.id, "kind": entry.kind, "amount_minor": entry.amount_minor, "currency": entry.currency, "category": entry.category})
                print(f"Zapisano {entry.kind}: {entry.amount_minor / 100:.2f} PLN. To wpis księgowy, nie przelew.")
            except (ValueError, TypeError) as exc:
                print(f"Nieprawidłowy wpis finansowy: {exc}")
        elif command == "/treasury":
            try:
                month = datetime.now(timezone.utc).strftime("%Y-%m")
                preview = treasury.preview(month, "PLN")
                split, shares = preview["split_bps"], preview["shares_minor"]
                print(f"Zysk netto {month}: {preview['net_profit_minor'] / 100:.2f} PLN")
                for key, label in (("owner", "Właściciel"), ("reserve", "Rezerwa"), ("growth", "Rozwój/serwer"), ("operations", "Operacje")):
                    print(f"{label}: {split[key] / 100:.0f}% — {shares[key] / 100:.2f} PLN")
                print("Status: już rozliczono" if preview["already_allocated"] else "Podgląd — bez zapisu.")
                for item in treasury.list_allocations(limit=12):
                    print(f"Historia {item.month}: {item.net_profit_minor / 100:.2f} PLN")
            except Exception as exc:
                print(f"Nie można odczytać skarbonki: {_safe_cli_error(exc)}")
        elif command.startswith("/treasury-split "):
            try:
                parts = [int(value.strip()) for value in task[len("/treasury-split "):].split(",")]
                if len(parts) != 4:
                    raise ValueError("Podaj cztery udziały procentowe.")
                split = dict(zip(("owner", "reserve", "growth", "operations"), (value * 100 for value in parts)))
                treasury.set_split(split, "PLN")
                print("Zapisano podział. Suma musi wynosić 100%; historyczne rozliczenia nie zmieniają się.")
            except (ValueError, TypeError) as exc:
                print(f"Nieprawidłowy podział: {exc}")
        elif command == "/treasury-allocate":
            try:
                month = datetime.now(timezone.utc).strftime("%Y-%m")
                preview = treasury.preview(month, "PLN")
                if preview["already_allocated"] or int(preview["net_profit_minor"]) <= 0:
                    raise ValueError("Brak dodatniego zysku do podziału albo miesiąc już rozliczono.")
                confirmation = input(f"Zapisać podział {preview['net_profit_minor'] / 100:.2f} PLN za {month}? Wpisz ALLOCATE: ")
                if confirmation != "ALLOCATE":
                    print("Anulowano. Nie zapisano rozliczenia.")
                    continue
                allocation = treasury.allocate(month, "PLN")
                audit.append("finance.profit_allocated", details={"month": month, "currency": "PLN", "net_profit_minor": allocation.net_profit_minor, "shares_minor": dict(allocation.shares_minor)})
                print("Zapisano rozliczenie księgowe. Nie wykonano przelewów ani wypłat.")
            except Exception as exc:
                print(f"Nie można rozliczyć zysku: {_safe_cli_error(exc)}")
        elif command == "/budget":
            print(budget.status())
        elif command == "/audit":
            print(audit.verify())
        elif command == "/backup":
            try:
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                target = create_backup(database, data_dir / "backups" / f"astra-{stamp}.db")
                print(f"Utworzono i zweryfikowano kopię bazy Astra: {target}")
                order_db = get_order_db_path()
                if order_db.exists():
                    order_target = create_backup(order_db, data_dir / "backups" / f"orders-{stamp}.db")
                    print(f"Utworzono i zweryfikowano kopię zapytań: {order_target}")
                    upload_dir = order_db.parent / "order_uploads"
                    if upload_dir.is_dir():
                        upload_target = create_directory_backup(upload_dir, data_dir / "backups" / f"order-uploads-{stamp}.zip")
                        print(f"Utworzono i zweryfikowano kopię plików referencyjnych: {upload_target}")
            except Exception as exc:
                print(f"Nie udało się ukończyć kopii zapasowej: {_safe_cli_error(exc)}")
        elif command == "/dead-letters":
            for job in scheduler.list_dead_letters():
                print(f"{job['id']} | próby: {job['attempts']}/{job['max_attempts']} | {job['dead_lettered_at']} | {job['dead_letter_reason']}")
        elif command.startswith("/job-retry "):
            try:
                job_id = task[len("/job-retry "):].strip()
                scheduler.retry_job(job_id)
                print("Zadanie przeniesiono z dead-letter do kolejki natychmiastowego wykonania.")
            except Exception as exc:
                print(f"Nie można ponowić zadania: {_safe_cli_error(exc)}")
        elif command.startswith("/job-show "):
            try:
                job = scheduler.get_job(task[len("/job-show "):].strip())
                print(f"{job['id']} | {job['name']} | interwał={job['interval_seconds']}s | następne={job['next_run']}")
                print(f"enabled={bool(job['enabled'])} | próby={job['attempts']}/{job['max_attempts']} | start={job['last_started'] or '-'}")
                print(f"lease={bool(job['lease_token'])} | dead-letter={bool(job['dead_lettered_at'])} | błąd={job['last_error'] or '-'}")
                print("Payload pominięty w podglądzie, aby nie wyświetlać potencjalnych danych wejściowych.")
            except (ValueError, KeyError) as exc:
                print(f"Nie można odczytać zadania: {type(exc).__name__}: {exc}")
        elif command.startswith("/job-pause ") or command.startswith("/job-resume "):
            try:
                resume = command.startswith("/job-resume ")
                prefix = "/job-resume " if resume else "/job-pause "
                scheduler.set_enabled(task[len(prefix):].strip(), resume)
                print("Włączono harmonogram." if resume else "Wstrzymano harmonogram. Aktywna praca nie jest przerywana.")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można zmienić stanu zadania: {type(exc).__name__}: {exc}")
        elif command.startswith("/job-reschedule "):
            try:
                _, job_id, minutes = task.split()
                updated = scheduler.reschedule(job_id, int(minutes) * 60)
                print(f"Zmieniono interwał na {updated['interval_seconds']} s; następne wykonanie: {updated['next_run']}")
            except (ValueError, KeyError, RuntimeError) as exc:
                print(f"Nie można zmienić harmonogramu: {type(exc).__name__}: {exc}")
        elif command.startswith("/job-cancel "):
            try:
                scheduler.cancel_job(task[len("/job-cancel "):].strip())
                print("Usunięto wstrzymane zadanie. Historia audytu i dane biznesowe pozostają bez zmian.")
            except (ValueError, KeyError, RuntimeError) as exc:
                print(f"Nie można usunąć zadania: {type(exc).__name__}: {exc}")
        elif command == "/jobs":
            for job in scheduler.list():
                print(f"{job['id']} | {job['name']} | {job['next_run']} | enabled={bool(job['enabled'])} | {job['last_error'] or ''}")
        elif command == "/analytics" or command.startswith("/analytics "):
            try:
                parts = task.split()
                if len(parts) > 2:
                    raise ValueError("Użycie: /analytics [YYYY-MM].")
                month = parts[1] if len(parts) == 2 else datetime.now(timezone.utc).strftime("%Y-%m")
                snapshot = analytics.snapshot(month=month, currency="PLN")
                snapshot_id = analytics_history.record(snapshot)
                print(f"Zapisano lokalny snapshot KPI #{snapshot_id} za {month}.")
                print(json.dumps({
                    "sales_total": snapshot["sales"]["total"],
                    "projects_total": snapshot["projects"]["total"],
                    "products_total": snapshot["products"]["total"],
                    "finance_balance_minor": snapshot["finance"]["balance_minor"],
                    "treasury_net_profit_minor": snapshot["treasury"]["net_profit_minor"],
                }, ensure_ascii=False, sort_keys=True))
                print("Snapshot zawiera wyłącznie agregaty; szacunki CRM nie są przychodem księgowym.")
            except (ValueError, TypeError, KeyError, RuntimeError) as exc:
                print(f"Nie można zapisać snapshotu Analytics: {type(exc).__name__}: {exc}")
        elif command == "/analytics-trend" or command.startswith("/analytics-trend "):
            try:
                parts = task.split()
                if len(parts) > 2:
                    raise ValueError("Użycie: /analytics-trend [limit].")
                limit = int(parts[1]) if len(parts) == 2 else 12
                for point in analytics_history.trend(limit=limit, currency="PLN"):
                    delta = point["delta"]
                    change = "pierwszy pomiar" if delta is None else (
                        f"Δ leady {delta['sales_total']:+d} | "
                        f"Δ projekty {delta['projects_total']:+d} | "
                        f"Δ produkty {delta['products_total']:+d} | "
                        f"Δ saldo {delta['balance_minor'] / 100:+.2f} PLN"
                    )
                    print(
                        f"{point['month']} | leady {point['sales_total']} | "
                        f"projekty {point['projects_total']} | produkty {point['products_total']} | "
                        f"saldo {point['balance_minor'] / 100:.2f} PLN | {change}"
                    )
            except (ValueError, TypeError) as exc:
                print(f"Nie można wyświetlić trendu Analytics: {exc}")
        elif command == "/analytics-history" or command.startswith("/analytics-history "):
            try:
                parts = task.split()
                if len(parts) > 2:
                    raise ValueError("Użycie: /analytics-history [limit].")
                limit = int(parts[1]) if len(parts) == 2 else 20
                for item in analytics_history.list_history(limit=limit):
                    print(
                        f"#{item['id']} | {item['captured_at']} | {item['month']} {item['currency']} "
                        f"| leady {item['sales']['total']} | projekty {item['projects_total']} "
                        f"| produkty {item['products_total']} | saldo {item['balance_minor']} "
                        f"| wynik {item['treasury_net_profit_minor']}"
                    )
            except (ValueError, TypeError) as exc:
                print(f"Nie można odczytać historii Analytics: {exc}")
        elif command == "/sales":
            try:
                leads = business.list_leads()
                overview = build_sales_overview(leads)
                print(f"\nCRM: {overview['total']} leadów")
                for status in ("new", "qualified", "proposal", "won", "lost"):
                    print(f"{status}: {overview['by_status'][status]}")
                print(f"Szacowana wartość otwartego pipeline'u: {overview['open_estimated_value_minor'] / 100:.2f} PLN")
                print(f"Szacowana wartość leadów wygranych: {overview['won_estimated_value_minor'] / 100:.2f} PLN")
                print("Uwaga: to wartości szacunkowe z CRM, nie otrzymane płatności ani prognoza przychodu.")
                print("\nNajbardziej kompletne rekordy — kolejny krok:")
                for item in rank_leads(leads, limit=10):
                    missing = ", ".join(item.missing_fields) or "brak"
                    print(f"{item.score:3d}/100 | {item.status:9s} | {item.company} | braki: {missing} | {item.next_step}")
            except (TypeError, ValueError, KeyError) as exc:
                print(f"Nie można przygotować raportu sprzedaży: {type(exc).__name__}: {exc}")
        elif command == "/leads":
            for lead in business.list_leads():
                print(f"{lead['id']} | {lead['company']} | {lead['status']} | {lead['need']}")
        elif command == "/products":
            for product in business.list_products():
                print(f"{product['id']} | {product['status']} | {product['title']} | {product['artifact_path'] or '-'}")
        elif command.startswith("/product-assets "):
            try:
                product_id = task[len("/product-assets "):].strip()
                assets = business.list_product_assets(product_id)
                if not assets:
                    print("Brak zasobów produktu.")
                for asset in assets:
                    print(f"{asset['path']} | {asset['bytes']} B | SHA-256 {asset['sha256']}")
                print(f"Zasoby: {len(assets)} | odczyt tylko metadanych; pliki nie są wykonywane.")
            except (ValueError, KeyError, TypeError, PermissionError, OSError, RuntimeError) as exc:
                print(f"Nie można wyświetlić zasobów produktu: {type(exc).__name__}: {exc}")
        elif command.startswith("/product-package-v2-verify "):
            try:
                product_id = task[len("/product-package-v2-verify "):].strip()
                report = business.verify_delivery_package_v2(product_id)
                audit.append("business.product_package_v2_verified", details={
                    "product_id": product_id, "artifact_sha256": report["artifact_sha256"],
                    "artifact_bytes": report["artifact_bytes"], "entries": report["entries"],
                })
                print(f"Paczka v2 poprawna: {report['package_path']}")
                print(f"SHA-256 artefaktu: {report['artifact_sha256']} | bajty: {report['artifact_bytes']}")
                print("Pliki: " + ", ".join(report["entries"]))
                print("Kontrola QA: " + ", ".join(report["qa_checks"]))
            except (ValueError, KeyError, TypeError, PermissionError, FileNotFoundError, RuntimeError) as exc:
                print(f"Weryfikacja paczki v2 nie powiodła się: {type(exc).__name__}: {exc}")
        elif command.startswith("/product-package-v2 "):
            try:
                product_id = task[len("/product-package-v2 "):].strip()
                artifact = business.create_delivery_package_v2(product_id)
                audit.append("business.product_package_v2_created", details={"product_id": product_id, "artifact": artifact})
                print(f"Utworzono paczkę v2: {Path('workspace') / artifact}")
                print("Paczka jest lokalna; nie została wysłana ani opublikowana.")
            except (ValueError, KeyError, TypeError, PermissionError, FileNotFoundError, RuntimeError) as exc:
                print(f"Nie można utworzyć paczki v2: {type(exc).__name__}: {exc}")
        elif command.startswith("/product-package "):
            try:
                product_id = task[len("/product-package "):].strip()
                artifact = business.create_delivery_package(product_id)
                audit.append("business.product_package_created", details={"product_id": product_id, "artifact": artifact})
                print(f"Utworzono paczkę przekazania: {Path('workspace') / artifact}")
                print("Paczka jest lokalna; nie została wysłana ani opublikowana.")
            except (ValueError, KeyError, TypeError, PermissionError, FileNotFoundError, RuntimeError) as exc:
                print(f"Nie można utworzyć paczki: {type(exc).__name__}: {exc}")
        elif command.startswith("/product-package-verify "):
            try:
                product_id = task[len("/product-package-verify "):].strip()
                report = business.verify_delivery_package(product_id)
                audit.append("business.product_package_verified", details={
                    "product_id": product_id, "artifact_sha256": report["artifact_sha256"],
                    "artifact_bytes": report["artifact_bytes"], "entries": report["entries"],
                })
                print(f"Paczka poprawna: {report['package_path']}")
                print(f"SHA-256 artefaktu: {report['artifact_sha256']} | bajty: {report['artifact_bytes']}")
                print("Pliki: " + ", ".join(report["entries"]))
                print("Kontrola QA: " + ", ".join(report["qa_checks"]))
            except (ValueError, KeyError, TypeError, PermissionError, FileNotFoundError, RuntimeError) as exc:
                print(f"Weryfikacja paczki nie powiodła się: {type(exc).__name__}: {exc}")
        elif command.startswith("/product-advance "):
            try:
                parts = [part.strip() for part in task[len("/product-advance "):].split("|", 1)]
                product_id = parts[0]
                product = next((item for item in business.list_products() if item["id"] == product_id), None)
                if product is None:
                    raise KeyError(product_id)
                if product["status"] == "ready":
                    confirmation = input(
                        f"To dostarczy produkt {product_id}. Wpisz dokładnie DELIVER, aby potwierdzić: "
                    )
                    if confirmation != "DELIVER":
                        print("Anulowano. Produkt nie został dostarczony.")
                        continue
                    status = business.advance_product(product_id, approved_delivery=True)
                else:
                    notes = parts[1] if len(parts) > 1 else None
                    status = business.advance_product(product_id, qa_notes=notes)
                print(f"Produkt {product_id}: {status}")
            except (ValueError, KeyError, TypeError, PermissionError) as exc:
                print(f"Nie można zmienić stanu produktu: {type(exc).__name__}: {exc}")
        elif command.startswith("/lead-tasks "):
            try:
                lead_id = task[len("/lead-tasks "):].strip()
                for item in business.list_lead_tasks(lead_id, limit=200):
                    print(f"{item['id']} | {item['status']} | {item['due_at'] or 'bez terminu'} | {item['title']} | {item['description']}")
            except (ValueError, KeyError) as exc:
                print(f"Nie można odczytać zadań CRM: {type(exc).__name__}: {exc}")
        elif command.startswith("/lead-task-add "):
            try:
                parts = [part.strip() for part in task[len("/lead-task-add "):].split("|", 3)]
                if len(parts) != 4:
                    raise ValueError("Wymagane: lead_id | tytuł | termin ISO 8601 lub pusty | opis.")
                task_id = business.add_lead_task(parts[0], parts[1], parts[3], parts[2] or None)
                print(f"Utworzono zadanie CRM: {task_id}")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można utworzyć zadania CRM: {type(exc).__name__}: {exc}")
        elif command.startswith("/lead-task-update "):
            try:
                parts = [part.strip() for part in task[len("/lead-task-update "):].split("|", 1)]
                if len(parts) != 2:
                    raise ValueError("Wymagane: task_id | open, done lub cancelled.")
                business.update_lead_task(parts[0], parts[1])
                print(f"Zaktualizowano zadanie CRM: {parts[0]}")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można zaktualizować zadania CRM: {type(exc).__name__}: {exc}")
        elif command.startswith("/lead-history "):
            try:
                lead_id = task[len("/lead-history "):].strip()
                if not lead_id:
                    raise ValueError("Podaj identyfikator leada.")
                for event in business.list_lead_events(lead_id, limit=200):
                    print(f"{event['created_at']} | {event['event_type']} | {event['summary']}")
            except (ValueError, KeyError) as exc:
                print(f"Nie można odczytać historii CRM: {type(exc).__name__}: {exc}")
        elif command.startswith("/lead-update "):
            try:
                parts = [part.strip() for part in task[len("/lead-update "):].split("|", 2)]
                if len(parts) != 3:
                    raise ValueError("Wymagane: id | status | notatki.")
                business.update_lead(parts[0], parts[1], parts[2])
                print(f"Zaktualizowano leada {parts[0]}.")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można zaktualizować leada: {type(exc).__name__}: {exc}")
        elif command == "/proposals" or command.startswith("/proposals "):
            try:
                parts = task.split()
                limit = int(parts[1]) if len(parts) > 1 else 100
                offset = int(parts[2]) if len(parts) > 2 else 0
                if len(parts) > 3:
                    raise ValueError("Użycie: /proposals [limit] [offset].")
                for proposal in proposals.list(limit=limit, offset=offset):
                    print(f"{proposal['id']} | {proposal['status']} | {proposal['title']} | {proposal['price_minor']} {proposal['currency']}")
            except (ValueError, TypeError) as exc:
                print(f"Nie można wyświetlić ofert: {exc}")
        elif command.startswith("/proposal-read "):
            try:
                proposal_id = task[len("/proposal-read "):].strip()
                proposal = proposals.get(proposal_id)
                print(proposals.read_artifact(proposal_id))
                print(f"Status oferty: {proposal['status']} | decyzja nie powoduje wysyłki.")
            except (ValueError, KeyError) as exc:
                print(f"Nie można odczytać oferty: {type(exc).__name__}: {exc}")
        elif command.startswith("/proposal-decide "):
            try:
                parts = [part.strip() for part in task[len("/proposal-decide "):].split("|", 1)]
                if len(parts) != 2 or parts[1] not in {"approve", "reject"}:
                    raise ValueError("Użycie: /proposal-decide <id> | approve albo reject.")
                proposal = proposals.get(parts[0])
                decision = "approved" if parts[1] == "approve" else "rejected"
                confirmation = input(
                    f"Zapisać lokalną decyzję {decision} dla oferty {parts[0]}? "
                    "Wpisz dokładnie APPROVE albo REJECT: "
                )
                required = "APPROVE" if decision == "approved" else "REJECT"
                if confirmation != required:
                    print("Anulowano. Status oferty nie został zmieniony.")
                    continue
                updated = proposals.update_status(parts[0], decision, expected_status="draft", confirmation=confirmation)
                print(f"Zapisano lokalną decyzję: {updated['status']}. Oferta nie została wysłana.")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można rozstrzygnąć oferty: {type(exc).__name__}: {exc}")
        elif command.startswith("/proposal-revise "):
            try:
                parts = [part.strip() for part in task[len("/proposal-revise "):].split("|")]
                if len(parts) != 7:
                    raise ValueError("Użycie: /proposal-revise <id> | <title> | <scope> | <deliverables> | <price_minor> | <currency> | <change_summary>.")
                new_id, artifact = proposals.create_revision(
                    parts[0], title=parts[1], scope=parts[2], deliverables=parts[3],
                    price_minor=int(parts[4]), currency=parts[5], change_summary=parts[6],
                )
                print(f"Utworzono nową wersję roboczą oferty {new_id}: {Path('workspace') / artifact}")
                print("Poprzednia zaakceptowana oferta pozostaje niezmieniona; nowa wersja wymaga osobnej akceptacji.")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można utworzyć rewizji oferty: {type(exc).__name__}: {exc}")
        elif command.startswith("/proposal-history "):
            try:
                proposal_id = task[len("/proposal-history "):].strip()
                proposals.get(proposal_id)
                try:
                    decision = proposals.get_decision(proposal_id)
                except KeyError:
                    print("Brak zapisanej decyzji; oferta pozostaje wersją roboczą.")
                else:
                    print(f"Decyzja: {decision['decision']}; osoba: {decision['actor']}; SHA-256 zakresu: {decision['scope_sha256']}")
                    print(f"Weryfikacja migawki: {'PASS' if proposals.verify_decision(proposal_id) else 'FAIL'}")
                revisions = proposals.list_revisions(proposal_id)
                if not revisions:
                    print("Brak zarejestrowanych rewizji zakresu.")
                for revision in revisions:
                    print(f"Rewizja {revision['previous_proposal_id']} -> {revision['new_proposal_id']}: {revision['change_summary']}")
            except (ValueError, KeyError, TypeError) as exc:
                print(f"Nie można odczytać historii oferty: {type(exc).__name__}: {exc}")
        elif command.startswith("/proposal-new "):
            try:
                parts = [part.strip() for part in task[len("/proposal-new "):].split("|")]
                if len(parts) != 6:
                    raise ValueError("Wymagane jest 6 pól oddzielonych znakiem |.")
                proposal_id, artifact = proposals.create(
                    parts[0], title=parts[1], scope=parts[2], deliverables=parts[3],
                    price_minor=int(parts[4]), currency=parts[5],
                )
                business.record_lead_event(parts[0], "proposal.created", f"Utworzono lokalny szkic oferty: {parts[1]}")
                print(f"Utworzono wersję roboczą oferty {proposal_id}: {Path('workspace') / artifact}")
                print("Oferta nie została wysłana. Przed wysłaniem sprawdź zakres, cenę i warunki.")
            except (ValueError, KeyError) as exc:
                print(f"Nie można utworzyć oferty: {exc}")
        elif command.startswith("/schedule "):
            try:
                _, minutes, description = task.split(maxsplit=2)
                job_id = scheduler.add("agent_task", int(minutes) * 60, {"task": description})
                print(f"Zapisano harmonogram: {job_id}")
            except (ValueError, TypeError) as exc:
                print(f"Błędna składnia: {exc}")
        elif command.startswith("/schedule-csv-report "):
            try:
                parts = task.split(maxsplit=4)
                if len(parts) not in {4, 5}:
                    raise ValueError("Użycie: /schedule-csv-report <minuty> <plik.csv> <raport.md> [kolumna_grupowania]")
                payload = {
                    "source_path": parts[2],
                    "output_path": parts[3],
                    "group_by": parts[4] if len(parts) == 5 else "",
                    "sum_columns": [],
                }
                job_id = scheduler.add("csv_report", int(parts[1]) * 60, payload)
                print(f"Zapisano lokalny raport CSV: {job_id}")
                print("Uruchom astra-worker, aby wykonać zaplanowane automatyzacje.")
            except (ValueError, TypeError) as exc:
                print(f"Błędna składnia: {exc}")
        elif command.startswith("/lead-add "):
            try:
                company, need = (part.strip() for part in task[len("/lead-add "):].split("|", 1))
                print(f"Zapisano leada: {business.add_lead(company, need)}")
            except ValueError as exc:
                print(f"Błędne dane: {exc}")
        elif command.startswith("/product-new "):
            try:
                title, description = (part.strip() for part in task[len("/product-new "):].split("|", 1))
                print(f"Utworzono produkt: {business.create_product(title, description)}")
            except ValueError as exc:
                print(f"Błędne dane: {exc}")
        elif command.startswith("/product-application "):
            try:
                product_id, manifest_path = (
                    part.strip() for part in task[len("/product-application "):].split("|", 1)
                )
                artifact = _build_product_application(business, workspace, product_id, manifest_path, audit)
                print(f"Utworzono statyczną aplikację: {artifact}")
                print("Aplikacja jest lokalna; nie została opublikowana ani wdrożona.")
            except (ValueError, KeyError, TypeError, PermissionError, OSError, RuntimeError) as exc:
                print(f"Nie można wygenerować aplikacji: {type(exc).__name__}: {exc}")
        elif command.startswith("/product-build "):
            try:
                product_id, headline, body = (part.strip() for part in task[len("/product-build "):].split("|", 2))
                print(f"Utworzono artefakt: {business.build_static_site(product_id, headline=headline, body=body)}")
            except (ValueError, KeyError) as exc:
                print(f"Nie można zbudować produktu: {exc}")
        elif command.startswith("/run-python "):
            relative = task[len("/run-python "):].strip()
            try:
                resolved = resolve_workspace_path("workspace", relative)
                normalized = resolved.relative_to(Path("workspace").resolve()).as_posix()
                confirmation = input(
                    f"UWAGA: uruchomisz {normalized} w izolowanym sandboxie. "
                    "To wykona kod z workspace. Wpisz dokładnie RUN, aby potwierdzić: "
                )
                if confirmation != "RUN":
                    print("Anulowano. Kod nie został uruchomiony.")
                    continue
                approval = approvals.issue(f"python:{normalized}")
                audit.append("python.execution_approved", details={"path": normalized})
                result = managed_executor.run_python(relative, approval.token)
                print(f"Kod wyjścia: {result.return_code} | timeout: {result.timed_out}\\n{result.output}")
            except Exception as exc:
                logger.error("Nie udało się bezpiecznie uruchomić kodu (%s)", _safe_cli_error(exc))
                print(f"Uruchomienie zablokowane: {_safe_cli_error(exc)}")
        elif command == "/clear":
            engine.agent.history.clear()
            print("Wyczyszczono historię rozmowy.")
        else:
            try:
                result = engine.run(task)
                print(f"Plan:\n{result.plan}\nOdpowiedź:\n{result.answer}\nWeryfikacja: {result.verification}")
            except ModelNotConfiguredError as exc:
                print(exc)
            except Exception as exc:
                logger.error("Błąd wykonania (%s)", _safe_cli_error(exc))
                print(f"Błąd: {_safe_cli_error(exc)}")


if __name__ == "__main__":
    main()
