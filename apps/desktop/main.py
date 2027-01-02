from __future__ import annotations

import json
import os
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any

from agents.base import BaseAgent, ModelNotConfiguredError
from api.order_intake import OrderStore
from business.order_notifications import OrderNotificationStore
from api.local_server import LocalStorefrontServer
from api.cloud_client import AstraCloudClient, CloudClientError
from business.pipeline import BusinessPipeline
from business.outreach import OutreachManager
from business.proposals import ProposalManager
from automation.scheduler import PersistentScheduler
from automation.recipes import CsvReportAutomation
from automation.worker import SchedulerWorker
from core.engine import AgentEngine
from core.error_handler import ErrorHandler
from core.paths import get_data_dir, get_workspace_dir, get_order_db_path
from core.health import collect_health
from tools.path_security import resolve_workspace_path
from tools.file_manager import FileManager
from tools.tool_executor import ToolExecutor
from storage.task_store import TaskStore
from security.audit import AuditLog
from security.permissions import ToolPermissionPolicy
from business.projects import ProjectStore
from business.treasury import TreasuryStore
from business.payment_control import PaymentControlStore
from business.sales import build_sales_overview, rank_leads
from storage.finance_store import FinanceStore
from apps.desktop.runtime import DesktopRuntimeController


class AstraDesktop:
    """Small, offline-first Tk desktop shell around the existing Astra services."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Astra AI")
        self.root.geometry("980x680")
        self.root.minsize(760, 520)
        self.data_dir = get_data_dir()
        self.workspace_dir = get_workspace_dir()
        database = self.data_dir / "astra.db"
        self.tool_approval_requests: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=8)
        audit = AuditLog(database)
        self.engine = AgentEngine(agent=BaseAgent(tools=ToolExecutor(FileManager(self.workspace_dir), permission_policy=ToolPermissionPolicy(approval_callback=self._request_tool_approval))), task_store=TaskStore(database), audit=audit, audit_tool_access=False)
        self.business = BusinessPipeline(database, workspace=self.workspace_dir)
        self.outreach = OutreachManager(database, workspace=self.workspace_dir)
        self.proposals = ProposalManager(database, workspace=self.workspace_dir)
        self.scheduler = PersistentScheduler(database)
        worker_engine = AgentEngine(
            agent=BaseAgent(tools=ToolExecutor(FileManager(self.workspace_dir), permission_policy=ToolPermissionPolicy())),
            task_store=TaskStore(database),
            audit=AuditLog(database),
            audit_tool_access=False,
        )
        self.scheduler_worker = SchedulerWorker(
            self.scheduler, engine=worker_engine, poll_seconds=2.0, batch_size=5,
            csv_automation=CsvReportAutomation(self.workspace_dir),
        )
        self.order_store = OrderStore(get_order_db_path())
        self.order_notifications = OrderNotificationStore(database)
        self.project_store = ProjectStore(database, workspace=self.workspace_dir)
        self.treasury = TreasuryStore(database)
        self.finance = FinanceStore(database)
        self.payment_control = PaymentControlStore(database)
        self.runtime_controller = DesktopRuntimeController(
            self.scheduler_worker, audit, self.data_dir, engines=(self.engine, worker_engine),
        )
        self.storefront_server = LocalStorefrontServer(
            database_path=get_order_db_path(), runtime=self.runtime_controller.runtime,
        )
        self.cloud_client: AstraCloudClient | None = None
        self.results: queue.Queue[tuple[str, Any]] = queue.Queue(maxsize=20)
        self.busy = False
        self._configure_theme()
        self._build()
        self.refresh()
        self.runtime_controller.start()
        self.refresh_runtime()
        self.worker_stop_event = self.runtime_controller.stop_event
        self.worker_thread = self.runtime_controller.thread
        self.root.after(150, self._drain_results)
        self.root.after(3000, self._poll_order_notifications)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _configure_theme(self) -> None:
        """Apply a restrained dark theme consistent with the Astra web identity."""
        self.root.configure(bg="#101116")
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background="#171920", foreground="#f4f4f7",
                        fieldbackground="#20232c", bordercolor="#343744",
                        lightcolor="#343744", darkcolor="#343744",
                        font=("Segoe UI", 10))
        style.configure("TFrame", background="#171920")
        style.configure("TLabel", background="#171920", foreground="#e7e7ee")
        style.configure("TNotebook", background="#101116", borderwidth=0)
        style.configure("TNotebook.Tab", background="#20232c", foreground="#a1a4b2",
                        padding=(16, 9), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", "#34304a")],
                  foreground=[("selected", "#c5b7ff")])
        style.configure("TButton", background="#34304a", foreground="#f4f4f7",
                        padding=(12, 8), borderwidth=0)
        style.map("TButton", background=[("active", "#514574"), ("disabled", "#252833")],
                  foreground=[("disabled", "#777b88")])
        style.configure("Treeview", background="#20232c", fieldbackground="#20232c",
                        foreground="#e7e7ee", rowheight=29, borderwidth=0)
        style.configure("Treeview.Heading", background="#292c37", foreground="#c5b7ff",
                        padding=(8, 7), borderwidth=0)
        style.map("Treeview", background=[("selected", "#454064")],
                  foreground=[("selected", "#ffffff")])
        style.configure("TEntry", fieldbackground="#20232c", foreground="#f4f4f7",
                        insertcolor="#f4f4f7")
        style.configure("TScrollbar", background="#292c37", troughcolor="#171920",
                        bordercolor="#171920", arrowcolor="#a1a4b2")

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x")
        ttk.Label(header, text="ASTRA AI", font=("Segoe UI", 20, "bold")).pack(side="left")
        self.status = ttk.Label(header, text="Lokalnie • model API wyłączony domyślnie")
        self.status.pack(side="right")
        self.tabs = ttk.Notebook(outer)
        self.tabs.pack(fill="both", expand=True, pady=(14, 0))

        chat = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(chat, text="Agent")
        self.transcript = tk.Text(chat, wrap="word", state="disabled", height=20,
                                  bg="#20232c", fg="#f4f4f7", insertbackground="#f4f4f7",
                                  selectbackground="#514574", relief="flat", padx=12, pady=10,
                                  font=("Segoe UI", 10))
        self.transcript.pack(fill="both", expand=True)
        compose = ttk.Frame(chat)
        compose.pack(fill="x", pady=(10, 0))
        self.prompt = tk.Text(compose, height=3, wrap="word", bg="#20232c", fg="#f4f4f7",
                              insertbackground="#f4f4f7", selectbackground="#514574",
                              relief="flat", padx=10, pady=8, font=("Segoe UI", 10))
        self.prompt.pack(side="left", fill="x", expand=True)
        self.send_button = ttk.Button(compose, text="Wyślij zadanie", command=self.send)
        self.send_button.pack(side="left", padx=(10, 0))
        self._write("Astra", "Witaj. Dane i zadania są przechowywane lokalnie. Model zdalny jest wyłączony, dopóki samodzielnie go nie skonfigurujesz.")

        tasks = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(tasks, text="Zadania")
        self.task_list = self._list_view(tasks, ("status", "title", "created"), (110, 500, 180))

        projects = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(projects, text="Projekty")
        self.project_list = self._list_view(projects, ("nazwa", "opis", "katalog", "utworzono"), (180, 300, 260, 180))
        ttk.Button(projects, text="Nowy projekt", command=self.create_project).pack(anchor="w", pady=(10, 0))

        automations = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(automations, text="Automatyzacje")
        self.job_list = self._list_view(automations, ("typ", "interwał", "aktywne", "następne uruchomienie", "błąd"), (130, 100, 90, 230, 250))
        automation_actions = ttk.Frame(automations)
        automation_actions.pack(fill="x", pady=(10, 0))
        ttk.Button(automation_actions, text="Zaplanuj raport CSV", command=self.schedule_csv_report).pack(side="left")
        ttk.Button(automation_actions, text="Włącz / wyłącz", command=self.toggle_job).pack(side="left", padx=(8, 0))
        ttk.Label(automations, text="Astra Desktop uruchamia automatyzacje automatycznie, gdy aplikacja jest otwarta. Alternatywnie: py -3.12 -m automation.worker").pack(anchor="w", pady=(10, 0))

        leads = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(leads, text="CRM")
        self.lead_list = self._list_view(leads, ("firma", "status", "potrzeba", "źródło"), (190, 100, 360, 180))
        lead_actions = ttk.Frame(leads)
        lead_actions.pack(fill="x", pady=(10, 0))
        ttk.Button(lead_actions, text="Dodaj lead", command=self.add_lead).pack(side="left")
        ttk.Button(lead_actions, text="Raport sprzedaży", command=self.show_sales_overview).pack(side="left", padx=(8, 0))
        ttk.Button(lead_actions, text="Status / notatka", command=self.update_selected_lead).pack(side="left", padx=(8, 0))
        ttk.Button(lead_actions, text="Zadania leada", command=self.manage_lead_tasks).pack(side="left", padx=(8, 0))
        ttk.Button(lead_actions, text="Importuj CSV", command=self.import_leads_csv).pack(side="left", padx=(8, 0))
        ttk.Button(lead_actions, text="Historia leada", command=self.show_lead_history).pack(side="left", padx=(8, 0))
        ttk.Button(lead_actions, text="Przygotuj szkic kontaktu", command=self.create_outreach_draft).pack(side="left", padx=(8, 0))
        ttk.Button(lead_actions, text="Przygotuj ofertę", command=self.create_proposal).pack(side="left", padx=(8, 0))

        clients = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(clients, text="Klienci")
        self.client_list = self._list_view(clients, ("firma / klient", "kontakt", "potrzeba", "status"), (190, 190, 390, 100))
        ttk.Label(clients, text="Lista pokazuje rekordy CRM oznaczone jako wygrane. Dane pozostają lokalne.").pack(anchor="w", pady=(10, 0))

        orders = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(orders, text="Zapytania")
        self.order_list = self._list_view(orders, ("klient", "usługa", "styl", "budżet", "plik", "status", "data"), (150, 150, 90, 110, 75, 90, 150))
        order_actions = ttk.Frame(orders)
        order_actions.pack(fill="x", pady=(10, 0))
        ttk.Button(order_actions, text="Szczegóły", command=self.show_order_details).pack(side="left")
        ttk.Button(order_actions, text="Przenieś do CRM", command=self.convert_order_to_lead).pack(side="left", padx=(8, 0))
        ttk.Button(order_actions, text="Przesuń etap", command=self.advance_order_status).pack(side="left", padx=(8, 0))
        ttk.Button(order_actions, text="Oznacz jako utracone", command=self.mark_order_lost).pack(side="left", padx=(8, 0))

        cloud = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(cloud, text="Astra Cloud")
        ttk.Label(cloud, text="Połącz aplikację PC z kontem Astra Cloud", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(cloud, text="Adres HTTPS usługi chmurowej:").pack(anchor="w", pady=(12, 4))
        self.cloud_url = tk.StringVar(value=os.getenv("ASTRA_CLOUD_URL", ""))
        ttk.Entry(cloud, textvariable=self.cloud_url, width=70).pack(anchor="w", fill="x")
        cloud_actions = ttk.Frame(cloud)
        cloud_actions.pack(anchor="w", pady=(8, 10))
        ttk.Button(cloud_actions, text="Zaloguj", command=self.cloud_login).pack(side="left")
        ttk.Button(cloud_actions, text="Odśwież zapytania", command=self.cloud_refresh_orders).pack(side="left", padx=(8, 0))
        ttk.Button(cloud_actions, text="Wyloguj", command=self.cloud_logout).pack(side="left", padx=(8, 0))
        self.cloud_status = ttk.Label(cloud, text="Niepołączono. Hasło i sesja nie są zapisywane na dysku.")
        self.cloud_status.pack(anchor="w", pady=(0, 10))
        self.cloud_order_list = self._list_view(
            cloud, ("klient", "e-mail", "usługa", "status", "budżet", "utworzono"),
            (150, 200, 180, 100, 120, 170),
        )
        self.cloud_order_list.bind("<<TreeviewSelect>>", lambda _event: self.cloud_refresh_messages())
        ttk.Label(cloud, text="Wiadomości do wybranego zapytania").pack(anchor="w", pady=(10, 4))
        cloud_message_frame = ttk.Frame(cloud)
        cloud_message_frame.pack(fill="both", expand=False)
        self.cloud_message_text = tk.Text(cloud_message_frame, height=8, wrap="word", state="disabled")
        self.cloud_message_text.pack(side="left", fill="both", expand=True)
        cloud_message_scroll = ttk.Scrollbar(cloud_message_frame, orient="vertical", command=self.cloud_message_text.yview)
        cloud_message_scroll.pack(side="right", fill="y")
        self.cloud_message_text.configure(yscrollcommand=cloud_message_scroll.set)
        cloud_message_actions = ttk.Frame(cloud)
        cloud_message_actions.pack(fill="x", pady=(6, 0))
        self.cloud_message_input = tk.StringVar()
        ttk.Entry(cloud_message_actions, textvariable=self.cloud_message_input).pack(side="left", fill="x", expand=True)
        ttk.Button(cloud_message_actions, text="Wyślij", command=self.cloud_send_message).pack(side="left", padx=(8, 0))
        ttk.Button(cloud_message_actions, text="Odśwież wątek", command=self.cloud_refresh_messages).pack(side="left", padx=(8, 0))
        ttk.Label(cloud, text="Wiadomości są wysyłane dopiero po kliknięciu Wyślij. Brak automatycznego outreachu.").pack(anchor="w", pady=(6, 0))
        ttk.Label(cloud, text="Synchronizacja dotyczy konta i zapytań. Wnioskowanie modelu oraz wykonywanie zadań pozostaje lokalne i nie uruchamia API modelu.").pack(anchor="w", pady=(4, 0))

        treasury = ttk.Frame(self.tabs, padding=14)
        self.tabs.add(treasury, text="Skarbonka")
        self.treasury_summary = ttk.Label(treasury, text="", justify="left")
        self.treasury_summary.pack(anchor="w", pady=(0, 12))
        self.treasury_allocations = self._list_view(
            treasury, ("miesiąc", "zysk netto", "właściciel", "rezerwa", "rozwój", "operacje"),
            (110, 120, 120, 110, 110, 110),
        )
        treasury_actions = ttk.Frame(treasury)
        treasury_actions.pack(fill="x", pady=(10, 0))
        ttk.Button(treasury_actions, text="Dodaj przychód", command=lambda: self.add_finance_entry("income")).pack(side="left")
        ttk.Button(treasury_actions, text="Dodaj koszt", command=lambda: self.add_finance_entry("expense")).pack(side="left", padx=(8, 0))
        ttk.Button(treasury_actions, text="Podgląd podziału", command=self.preview_treasury).pack(side="left")
        ttk.Button(treasury_actions, text="Zmień procenty", command=self.edit_treasury_split).pack(side="left", padx=(8, 0))
        ttk.Button(treasury_actions, text="Zapisz rozliczenie miesiąca", command=self.allocate_treasury).pack(side="left", padx=(8, 0))
        ttk.Label(treasury, text="Podział dotyczy zapisanego zysku netto. To lokalny zapis księgowy — Astra nie wykonuje przelewów ani wypłat.").pack(anchor="w", pady=(10, 0))
        ttk.Separator(treasury, orient="horizontal").pack(fill="x", pady=12)
        ttk.Label(treasury, text="Płatności projektu — saldo rejestru i dyspozycje").pack(anchor="w")
        self.payment_summary = ttk.Label(treasury, text="", justify="left")
        self.payment_summary.pack(anchor="w", pady=(6, 8))
        self.payment_requests = self._list_view(
            treasury, ("status", "kwota", "cel", "opis"), (170, 110, 220, 260)
        )
        payment_actions = ttk.Frame(treasury)
        payment_actions.pack(fill="x", pady=(8, 0))
        ttk.Button(payment_actions, text="Wniosek o wypłatę", command=self.request_treasury_payout).pack(side="left")
        ttk.Button(payment_actions, text="Dodaj koszt cykliczny", command=self.add_recurring_treasury_cost).pack(side="left", padx=(8, 0))
        ttk.Button(payment_actions, text="Utwórz należne dyspozycje", command=self.queue_treasury_costs).pack(side="left", padx=(8, 0))
        ttk.Label(treasury, text="To kolejka i rejestr — nie konto bankowe. Wypłaty i rachunki wymagają zewnętrznego, uprawnionego dostawcy i zatwierdzenia opiekuna.").pack(anchor="w", pady=(8, 0))

        products = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(products, text="Produkty")
        self.product_list = self._list_view(products, ("status", "produkt", "artefakt"), (120, 280, 390))
        ttk.Button(products, text="Utwórz stronę demonstracyjną i paczkę", command=self.create_demo_site).pack(anchor="w", pady=(10, 0))

        system = ttk.Frame(self.tabs, padding=14)
        self.tabs.add(system, text="Ustawienia")
        self.health_label = ttk.Label(system, text="Odczyt stanu systemu…", justify="left")
        self.health_label.pack(anchor="w")
        ttk.Label(system, text="Ustawienia modelu (odczyt):").pack(anchor="w", pady=(16, 4))
        self.model_settings = ttk.Label(system, text="", justify="left")
        self.model_settings.pack(anchor="w")
        ttk.Label(system, text="Lokalne przechowywanie danych:").pack(anchor="w", pady=(16, 4))
        self.storage_settings = ttk.Label(system, text="", justify="left")
        self.storage_settings.pack(anchor="w")
        ttk.Label(system, text="Lokalny sklep (dostępny tylko na tym komputerze):").pack(anchor="w", pady=(16, 4))
        self.storefront_status = ttk.Label(system, text="Zatrzymany")
        self.storefront_status.pack(anchor="w")
        storefront_actions = ttk.Frame(system)
        storefront_actions.pack(anchor="w", pady=(6, 0))
        ttk.Button(storefront_actions, text="Uruchom sklep", command=self.start_storefront).pack(side="left")
        ttk.Button(storefront_actions, text="Otwórz w przeglądarce", command=self.open_storefront).pack(side="left", padx=(8, 0))
        ttk.Button(storefront_actions, text="Zatrzymaj sklep", command=self.stop_storefront).pack(side="left", padx=(8, 0))
        ttk.Label(system, text="To jest lokalny podgląd/test. Nie udostępnia sklepu klientom przez Internet.").pack(anchor="w", pady=(6, 0))
        ttk.Label(system, text="Klucze API konfiguruj poza aplikacją. Panel ich nie wyświetla ani nie zapisuje.").pack(anchor="w", pady=(8, 0))
        ttk.Label(system, text="Astra nie wysyła ofert, nie publikuje i nie wykonuje płatności.").pack(anchor="w")
        ttk.Button(system, text="Odśwież dane", command=self.refresh).pack(anchor="w", pady=16)

        runtime_tab = ttk.Frame(self.tabs, padding=14)
        self.tabs.add(runtime_tab, text="Diagnostyka")
        ttk.Label(runtime_tab, text="Stan usług lokalnych", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        self.runtime_summary = ttk.Label(runtime_tab, text="Odczyt stanu runtime…", justify="left")
        self.runtime_summary.pack(anchor="w", pady=(6, 10))
        runtime_actions = ttk.Frame(runtime_tab)
        runtime_actions.pack(anchor="w", pady=(0, 10))
        ttk.Button(runtime_actions, text="Odśwież diagnostykę", command=self.refresh_runtime).pack(side="left")
        ttk.Button(runtime_actions, text="Uruchom usługi", command=self.start_runtime_services).pack(side="left", padx=(8, 0))
        ttk.Button(runtime_actions, text="Zatrzymaj usługi", command=self.stop_runtime_services).pack(side="left", padx=(8, 0))
        ttk.Button(runtime_actions, text="Wstrzymaj zadania", command=self.pause_execution).pack(side="left", padx=(8, 0))
        ttk.Button(runtime_actions, text="Wznów zadania", command=self.resume_execution).pack(side="left", padx=(8, 0))
        ttk.Label(runtime_tab, text="Moduły i cykl życia").pack(anchor="w", pady=(4, 4))
        self.runtime_modules = self._list_view(
            runtime_tab, ("moduł", "stan", "włączony", "kod błędu"),
            (220, 130, 100, 220),
        )
        ttk.Label(runtime_tab, text="Ostatnie zdarzenia (bez treści zadań i payloadów)").pack(anchor="w", pady=(12, 4))
        self.runtime_events = self._list_view(
            runtime_tab, ("czas UTC", "zdarzenie"),
            (260, 360),
        )
        self.refresh_runtime()

    @staticmethod
    def _list_view(parent: ttk.Frame, columns: tuple[str, ...], widths: tuple[int, ...]) -> ttk.Treeview:
        tree = ttk.Treeview(parent, columns=columns, show="headings")
        for column, width in zip(columns, widths):
            tree.heading(column, text=column.capitalize())
            tree.column(column, width=width, stretch=True)
        tree.pack(fill="both", expand=True)
        return tree

    def _write(self, who: str, text: str) -> None:
        self.transcript.configure(state="normal")
        self.transcript.insert("end", f"{who}: {text}\n\n")
        self.transcript.see("end")
        self.transcript.configure(state="disabled")

    def _request_tool_approval(self, tool: str, details: dict[str, Any]) -> bool:
        """Ask the desktop operator on the Tk main thread; timeout means deny."""
        completed = threading.Event()
        request = {"tool": tool, "details": details, "completed": completed, "approved": False}
        try:
            self.tool_approval_requests.put_nowait(request)
        except queue.Full:
            return False
        if not completed.wait(timeout=120):
            return False
        return request["approved"] is True

    def _drain_tool_approvals(self) -> None:
        """Render at most one bounded approval prompt on the UI thread."""
        try:
            request = self.tool_approval_requests.get_nowait()
        except queue.Empty:
            return
        details = request["details"]
        path = str(details.get("path", "(brak ścieżki)"))[:240]
        size = details.get("content_bytes", 0)
        digest = str(details.get("content_sha256", ""))[:16]
        try:
            request["approved"] = messagebox.askyesno(
                "Zgoda na zapis pliku",
                f"Agent Astra prosi o jednorazową zgodę na zapis.\n\n"
                f"Narzędzie: {request['tool']}\nPlik w workspace: {path}\n"
                f"Rozmiar treści: {size} B\nSHA-256: {digest}\n\n"
                "Zezwolić na tę pojedynczą operację?",
                parent=self.root,
            )
        except Exception:
            request["approved"] = False
        finally:
            request["completed"].set()

    def send(self) -> None:
        if self.busy:
            return
        task = self.prompt.get("1.0", "end").strip()
        if not task:
            return
        self.prompt.delete("1.0", "end")
        self._write("Ty", task)
        self.busy = True
        self.send_button.configure(state="disabled", text="Pracuję…")
        threading.Thread(target=self._run_task, args=(task,), daemon=True).start()

    def _run_task(self, task: str) -> None:
        try:
            result = self.engine.run(task)
            self.results.put(("success", result))
        except Exception as exc:
            self.results.put(("error", (type(exc).__name__, ErrorHandler.classify(exc).message)))

    def _drain_results(self) -> None:
        self._drain_tool_approvals()
        try:
            while True:
                kind, payload = self.results.get_nowait()
                self.busy = False
                self.send_button.configure(state="normal", text="Wyślij zadanie")
                if kind == "success":
                    self._write("Astra", payload.answer + "\nWeryfikacja: " + payload.verification)
                else:
                    name, detail = payload
                    if name == "ModelNotConfiguredError":
                        detail = "Agent działa lokalnie, ale model nie jest skonfigurowany. Nie wysłano żądania API. Skonfiguruj model dopiero wtedy, gdy będziesz gotowy."
                    self._write("Astra", f"Nie udało się wykonać zadania ({name}): {detail}")
                self.refresh()
        except queue.Empty:
            pass
        self.root.after(150, self._drain_results)

    def _poll_order_notifications(self) -> None:
        """Show a local desktop alert once for every newly received order."""
        try:
            new_orders = self.order_notifications.poll(self.order_store)
            if new_orders:
                self.refresh()
                names = ", ".join(
                    f"{item.get('name', 'Klient')} ({item.get('service', 'usługa')})"
                    for item in new_orders[:5]
                )
                extra = f"\n…i {len(new_orders) - 5} kolejnych." if len(new_orders) > 5 else ""
                self.root.bell()
                messagebox.showinfo(
                    "Nowe zapytanie do Astry",
                    f"Otrzymano {len(new_orders)} nowe zapytanie/zapytania:\n{names}{extra}\n\nOtwórz zakładkę „Zapytania”, aby sprawdzić szczegóły.",
                    parent=self.root,
                )
        except Exception as exc:
            # Keep the desktop usable; a transient database lock is retried next poll.
            self.status.configure(text=f"Powiadomienia oczekują na ponowienie: {type(exc).__name__}")
        finally:
            if self.root.winfo_exists():
                self.root.after(10000, self._poll_order_notifications)

    def show_order_details(self) -> None:
        selected = self.order_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz zapytanie.")
            return
        order = self.order_store.get_by_id(selected[0])
        if order is None:
            messagebox.showerror("Astra AI", "Nie znaleziono zapytania.")
            return
        try:
            requirements = json.loads(order.get("requirements", "{}"))
        except (TypeError, json.JSONDecodeError):
            requirements = {}
        estimate = f"{int(order.get('estimate_min_minor', 0)) // 100}–{int(order.get('estimate_max_minor', 0)) // 100} PLN"
        attachment = order.get("attachment_path") or "Brak"
        lines = [
            f"Klient: {order['name']}",
            f"E-mail: {order['email']}",
            f"Usługa: {order['service']} / {order['detail']}",
            f"Styl: {order['style']}",
            f"Złożoność: {order.get('complexity', 'standard')}",
            f"Budżet orientacyjny: {estimate}",
            f"Status: {order['status']}",
            f"Opis: {order.get('description') or '—'}",
            "Wymagania:",
            *[f"  {key}: {value or '—'}" for key, value in requirements.items()],
            f"Załącznik: {attachment}",
            f"SHA-256: {order.get('attachment_sha256') or '—'}",
        ]
        window = tk.Toplevel(self.root)
        window.title("Szczegóły zapytania")
        window.geometry("680x520")
        view = tk.Text(window, wrap="word", bg="#20232c", fg="#f4f4f7",
                       relief="flat", padx=12, pady=10)
        view.pack(fill="both", expand=True, padx=10, pady=10)
        view.insert("1.0", "\n".join(lines))
        view.configure(state="disabled")

    def advance_order_status(self) -> None:
        selected = self.order_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz zapytanie.")
            return
        try:
            status = self.order_store.advance_status(selected[0])
            self.refresh()
            messagebox.showinfo("Astra AI", f"Zmieniono etap zapytania na: {status}. Nie wysłano wiadomości.")
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się zmienić etapu: {type(exc).__name__}: {exc}")

    def mark_order_lost(self) -> None:
        selected = self.order_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz zapytanie.")
            return
        if not messagebox.askyesno("Zamknij zapytanie", "Oznaczyć wybrane zapytanie jako utracone?"):
            return
        if self.order_store.mark_lost(selected[0]):
            self.refresh()
            messagebox.showinfo("Astra AI", "Zapytanie zamknięte lokalnie.")
        else:
            messagebox.showwarning("Astra AI", "Nie można zamknąć zapytania o tym statusie. Odśwież listę.")

    def schedule_csv_report(self) -> None:
        minutes_text = simpledialog.askstring("Raport CSV", "Co ile minut uruchamiać raport? (minimum 1)", parent=self.root)
        if minutes_text is None:
            return
        source = simpledialog.askstring("Raport CSV", "Ścieżka pliku CSV wewnątrz workspace:", parent=self.root)
        if source is None:
            return
        output = simpledialog.askstring("Raport CSV", "Ścieżka raportu Markdown wewnątrz workspace:", parent=self.root)
        if output is None:
            return
        group_by = simpledialog.askstring("Raport CSV", "Kolumna grupowania (opcjonalnie):", parent=self.root)
        if group_by is None:
            group_by = ""
        try:
            minutes = int(minutes_text)
            if not source.strip() or not output.strip():
                raise ValueError("Ścieżka źródła i raportu są wymagane.")
            source_path = resolve_workspace_path(self.workspace_dir, source.strip())
            output_path = resolve_workspace_path(self.workspace_dir, output.strip())
            if source_path == output_path or not source_path.is_file():
                raise ValueError("Wybierz istniejący plik CSV i inną ścieżkę raportu w workspace.")
            job_id = self.scheduler.add(
                "csv_report", minutes * 60,
                {"source_path": source.strip(), "output_path": output.strip(),
                 "group_by": group_by.strip(), "sum_columns": []},
            )
            self.refresh()
            messagebox.showinfo("Astra AI", f"Zapisano harmonogram {job_id}. Uruchom osobno astra-worker, aby wykonywać zadania.")
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się zaplanować raportu: {type(exc).__name__}: {exc}")

    def toggle_job(self) -> None:
        selected = self.job_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz harmonogram.")
            return
        try:
            job = next((item for item in self.scheduler.list() if item["id"] == selected[0]), None)
            if job is None:
                raise KeyError(selected[0])
            self.scheduler.set_enabled(selected[0], not bool(job["enabled"]))
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się zmienić harmonogramu: {type(exc).__name__}: {exc}")

    def start_storefront(self) -> None:
        try:
            url = self.storefront_server.start()
            self.storefront_status.configure(text=f"Uruchomiony lokalnie: {url}")
            messagebox.showinfo("Astra AI", f"Lokalny sklep działa pod adresem:\n{url}\nNie jest publicznie dostępny w Internecie.")
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się uruchomić lokalnego sklepu: {type(exc).__name__}: {exc}")

    def open_storefront(self) -> None:
        url = self.storefront_server.url
        if not url:
            messagebox.showinfo("Astra AI", "Najpierw uruchom lokalny sklep.")
            return
        webbrowser.open(url)

    def stop_storefront(self) -> None:
        try:
            self.storefront_server.stop()
            self.storefront_status.configure(text="Zatrzymany")
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się zatrzymać sklepu: {type(exc).__name__}: {exc}")

    def create_project(self) -> None:
        name = simpledialog.askstring("Nowy projekt", "Nazwa projektu:", parent=self.root)
        if name is None:
            return
        description = simpledialog.askstring("Nowy projekt", "Opis / zakres (opcjonalnie):", parent=self.root)
        if description is None:
            description = ""
        try:
            project = self.project_store.create(name, description)
            self.refresh()
            messagebox.showinfo(
                "Astra AI",
                f"Projekt utworzony lokalnie.\nKatalog: {project['workspace_path']}\n"
                "Pliki projektu pozostają w workspace Astry.",
            )
        except (TypeError, ValueError, OSError) as exc:
            messagebox.showerror("Astra AI", f"Nie udało się utworzyć projektu: {exc}")

    def import_leads_csv(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Import leadów z CSV",
            filetypes=[("Pliki CSV", "*.csv"), ("Wszystkie pliki", "*.*")],
        )
        if not selected:
            return
        try:
            result = self.business.import_leads_csv(selected)
            self.refresh()
            message = (
                f"Dodano: {result['created']}\nDuplikaty pominięte: {result['duplicates']}\n"
                f"Odrzucone rekordy: {result['rejected']}"
            )
            if result["errors"]:
                message += "\n\nBłędy (maks. 20):\n" + "\n".join(result["errors"])
            message += "\n\nImport zapisuje dane lokalnie. Nie pobiera stron i nie wysyła wiadomości."
            messagebox.showinfo("Import CRM", message)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Import CRM", f"Nie udało się zaimportować CSV: {exc}")

    def show_lead_history(self) -> None:
        selected = self.lead_list.selection()
        if not selected:
            messagebox.showinfo("Historia CRM", "Najpierw wybierz lead.")
            return
        try:
            events = self.business.list_lead_events(selected[0], limit=200)
            leads = self.business.list_leads()
            lead = next((item for item in leads if item["id"] == selected[0]), None)
            if lead is None:
                raise KeyError(selected[0])
            window = tk.Toplevel(self.root)
            window.title(f"Historia CRM — {lead['company']}")
            window.geometry("860x480")
            view = ttk.Treeview(window, columns=("date", "event", "summary"), show="headings")
            view.heading("date", text="Data")
            view.heading("event", text="Zdarzenie")
            view.heading("summary", text="Szczegóły")
            view.column("date", width=170, stretch=False)
            view.column("event", width=180, stretch=False)
            view.column("summary", width=470, stretch=True)
            view.pack(fill="both", expand=True, padx=10, pady=10)
            labels = {
                "lead.created": "Dodano lead",
                "lead.updated": "Aktualizacja leada",
                "proposal.created": "Utworzono ofertę",
                "outreach.draft_created": "Szkic kontaktu",
                "order.converted": "Zapytanie w CRM",
            }
            for event in events:
                view.insert(
                    "",
                    "end",
                    values=(
                        event["created_at"].replace("T", " ").replace("+00:00", " UTC"),
                        labels.get(event["event_type"], event["event_type"]),
                        event["summary"],
                    ),
                )
        except Exception as exc:
            messagebox.showerror("Historia CRM", f"Nie udało się odczytać historii: {type(exc).__name__}: {exc}")

    def show_sales_overview(self) -> None:
        try:
            leads = self.business.list_leads()
            overview = build_sales_overview(leads)
            lines = [
                f"Liczba leadów: {overview['total']}",
                *(f"{status}: {overview['by_status'][status]}" for status in ("new", "qualified", "proposal", "won", "lost")),
                f"Otwarty pipeline (szacunki): {overview['open_estimated_value_minor'] / 100:.2f} PLN",
                f"Wygrane rekordy (szacunki): {overview['won_estimated_value_minor'] / 100:.2f} PLN",
                f"Średnia kompletność danych: {overview['average_record_completeness']:.1f}/100",
                "",
                "Najbardziej kompletne rekordy:",
            ]
            for item in rank_leads(leads, limit=10):
                missing = ", ".join(item.missing_fields) or "brak"
                lines.append(f"{item.score}/100 | {item.company} | braki: {missing}")
                lines.append(f"  Następny krok: {item.next_step}")
            lines.extend((
                "",
                "Wyniki są oceną kompletności danych, nie szansą sprzedaży. Wartości CRM nie oznaczają otrzymanych pieniędzy.",
                "Raport nie wyszukuje firm i nie wysyła wiadomości.",
            ))
            messagebox.showinfo("Raport sprzedaży", "\n".join(lines), parent=self.root)
        except (TypeError, ValueError, KeyError) as exc:
            messagebox.showerror("Raport sprzedaży", f"Nie udało się przygotować raportu: {type(exc).__name__}: {exc}", parent=self.root)

    def add_lead(self) -> None:
        company = simpledialog.askstring("Nowy lead", "Nazwa firmy:", parent=self.root)
        if company is None:
            return
        need = simpledialog.askstring("Nowy lead", "Potrzeba / zauważona szansa:", parent=self.root)
        if need is None:
            return
        contact = simpledialog.askstring("Nowy lead", "Publiczny kontakt (opcjonalnie):", parent=self.root)
        if contact is None:
            contact = ""
        source = simpledialog.askstring("Nowy lead", "Źródło (np. katalog firm, polecenie, lokalna firma):", parent=self.root)
        if source is None or not source.strip():
            source = "manual"
        source_url = simpledialog.askstring("Nowy lead", "Publiczny adres HTTPS źródła (opcjonalnie):", parent=self.root)
        if source_url is None:
            source_url = ""
        try:
            self.business.add_lead(company, need, contact or None, source=source, source_url=source_url)
            self.refresh()
            messagebox.showinfo("Astra AI", "Lead zapisany lokalnie. Nie wysłano żadnej wiadomości.")
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się dodać leada: {type(exc).__name__}: {exc}")

    def update_selected_lead(self) -> None:
        selected = self.lead_list.selection()
        if not selected:
            messagebox.showinfo("CRM", "Najpierw wybierz lead.")
            return
        lead = next((item for item in self.business.list_leads() if item["id"] == selected[0]), None)
        if lead is None:
            messagebox.showerror("CRM", "Nie znaleziono leada. Odśwież listę.")
            return
        statuses = ("new", "qualified", "proposal", "won", "lost")
        current = lead["status"]
        status = simpledialog.askstring(
            "Status leada",
            "Wybierz status: new, qualified, proposal, won, lost",
            initialvalue=current, parent=self.root,
        )
        if status is None:
            return
        status = status.strip().lower()
        if status not in statuses:
            messagebox.showerror("CRM", "Nieprawidłowy status. Dozwolone: " + ", ".join(statuses))
            return
        notes = simpledialog.askstring(
            "Notatka CRM", "Notatka do historii (opcjonalnie):",
            initialvalue=lead.get("notes", ""), parent=self.root,
        )
        if notes is None:
            return
        try:
            self.business.update_lead(selected[0], status, notes)
            self.refresh()
            messagebox.showinfo("CRM", "Zapisano status i notatkę. Zmiana jest widoczna w historii leada.")
        except Exception as exc:
            messagebox.showerror("CRM", f"Nie udało się zaktualizować leada: {type(exc).__name__}: {exc}")

    def manage_lead_tasks(self) -> None:
        selected = self.lead_list.selection()
        if not selected:
            messagebox.showinfo("Zadania CRM", "Najpierw wybierz lead.")
            return
        lead = next((item for item in self.business.list_leads() if item["id"] == selected[0]), None)
        if lead is None:
            messagebox.showerror("Zadania CRM", "Nie znaleziono leada. Odśwież listę.")
            return
        window = tk.Toplevel(self.root)
        window.title(f"Zadania — {lead['company']}")
        window.geometry("900x500")
        view = ttk.Treeview(window, columns=("status", "title", "due", "description"), show="headings")
        for key, label, width in (("status", "Status", 100), ("title", "Zadanie", 230), ("due", "Termin UTC", 190), ("description", "Opis", 340)):
            view.heading(key, text=label)
            view.column(key, width=width, stretch=(key == "description"))
        view.pack(fill="both", expand=True, padx=10, pady=10)
        def refresh_tasks() -> None:
            for item in view.get_children():
                view.delete(item)
            for task in self.business.list_lead_tasks(selected[0], limit=200):
                view.insert("", "end", iid=task["id"], values=(
                    task["status"], task["title"], task.get("due_at") or "—", task["description"],
                ))
        def add_task() -> None:
            title = simpledialog.askstring("Nowe zadanie", "Tytuł zadania:", parent=window)
            if title is None:
                return
            description = simpledialog.askstring("Nowe zadanie", "Opis (opcjonalnie):", parent=window)
            if description is None:
                return
            due_at = simpledialog.askstring(
                "Termin zadania", "ISO 8601 z offsetem, np. 2027-01-10T12:00:00+01:00 (puste = bez terminu):",
                parent=window,
            )
            if due_at is None:
                return
            try:
                self.business.add_lead_task(selected[0], title, description, due_at or None)
                refresh_tasks()
            except Exception as exc:
                messagebox.showerror("Zadania CRM", f"Nie udało się dodać zadania: {type(exc).__name__}: {exc}", parent=window)
        def update_task(status: str) -> None:
            task_ids = view.selection()
            if not task_ids:
                messagebox.showinfo("Zadania CRM", "Najpierw wybierz zadanie.", parent=window)
                return
            try:
                self.business.update_lead_task(task_ids[0], status)
                refresh_tasks()
            except Exception as exc:
                messagebox.showerror("Zadania CRM", f"Nie udało się zmienić zadania: {type(exc).__name__}: {exc}", parent=window)
        actions = ttk.Frame(window)
        actions.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(actions, text="Dodaj zadanie", command=add_task).pack(side="left")
        ttk.Button(actions, text="Zakończ", command=lambda: update_task("done")).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Anuluj", command=lambda: update_task("cancelled")).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Wznów", command=lambda: update_task("open")).pack(side="left", padx=(8, 0))
        refresh_tasks()

    def create_outreach_draft(self) -> None:
        selected = self.lead_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz lead z CRM.")
            return
        offer = simpledialog.askstring(
            "Szkic kontaktu",
            "Opisz konkretną propozycję dla tej firmy (bez niepotwierdzonych obietnic):",
            parent=self.root,
        )
        if offer is None or not offer.strip():
            return
        try:
            relative, draft = self.outreach.create_draft(selected[0], offer.strip())
            self.business.record_lead_event(selected[0], "outreach.draft_created", "Utworzono lokalny szkic kontaktu; nie został wysłany.")
            window = tk.Toplevel(self.root)
            window.title("Szkic kontaktu — nie wysłano")
            window.geometry("720x560")
            text = tk.Text(window, wrap="word", bg="#20232c", fg="#f4f4f7",
                           insertbackground="#f4f4f7", relief="flat", padx=12, pady=10)
            text.pack(fill="both", expand=True, padx=10, pady=10)
            text.insert("1.0", draft)
            actions = ttk.Frame(window)
            actions.pack(fill="x", padx=10, pady=(0, 10))
            ttk.Button(actions, text="Kopiuj tekst", command=lambda: self._copy_draft(draft)).pack(side="left")
            ttk.Label(actions, text=f"Zapisano lokalnie: {relative} • niczego nie wysłano").pack(side="left", padx=10)
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się przygotować szkicu: {type(exc).__name__}: {exc}")

    def _copy_draft(self, draft: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(draft)
        self.root.update()
        messagebox.showinfo("Astra AI", "Skopiowano szkic. Nie został wysłany.")

    def create_proposal(self) -> None:
        selected = self.lead_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz lead z CRM.")
            return
        title = simpledialog.askstring("Nowa oferta", "Tytuł oferty:", parent=self.root)
        if title is None:
            return
        scope = simpledialog.askstring("Nowa oferta", "Zakres prac:", parent=self.root)
        if scope is None:
            return
        deliverables = simpledialog.askstring("Nowa oferta", "Co klient otrzyma:", parent=self.root)
        if deliverables is None:
            return
        amount = simpledialog.askstring("Nowa oferta", "Cena w PLN (np. 350,00):", parent=self.root)
        if amount is None:
            return
        try:
            normalized = amount.strip().replace(",", ".")
            value = Decimal(normalized)
            if not value.is_finite() or value < 0 or value > Decimal("10000000000"):
                raise ValueError("Cena poza zakresem.")
            price_minor = int((value * 100).quantize(Decimal("1")))
            proposal_id, relative = self.proposals.create(
                selected[0], title=title, scope=scope, deliverables=deliverables,
                price_minor=price_minor,
            )
            self.business.record_lead_event(selected[0], "proposal.created", f"Utworzono lokalny szkic oferty: {title}")
            messagebox.showinfo("Astra AI", f"Zapisano szkic oferty: {relative}\nOferta nie została wysłana.")
        except (InvalidOperation, ValueError, KeyError) as exc:
            messagebox.showerror("Astra AI", f"Nie udało się utworzyć oferty: {exc}")
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Błąd tworzenia oferty: {type(exc).__name__}: {exc}")

    def create_demo_site(self) -> None:
        title = simpledialog.askstring("Nowa strona demo", "Tytuł / nazwa projektu:", parent=self.root)
        if title is None:
            return
        description = simpledialog.askstring("Nowa strona demo", "Opis i treść główna:", parent=self.root)
        if description is None:
            return
        style = simpledialog.askstring("Styl strony", "Wybierz: modern, elegant, bold, friendly (domyślnie modern):", parent=self.root)
        style = (style or "modern").strip().lower()
        services_text = simpledialog.askstring("Sekcje usług", "Usługi oddziel przecinkami (opcjonalnie):", parent=self.root)
        services = [item.strip() for item in (services_text or "").split(",") if item.strip()]
        try:
            product_id = self.business.create_product(title, description)
            self.business.advance_product(product_id)
            self.business.advance_product(product_id)
            artifact = self.business.build_static_site(
                product_id, headline=title, body=description, style=style, services=services,
            )
            self.business.advance_product(product_id, qa_notes="Zakres i treść przekazane do automatycznej kontroli HTML.")
            self.business.advance_product(product_id, qa_notes="Automatyczna kontrola HTML przeszła. Wymagana ręczna kontrola w przeglądarce przed przekazaniem klientowi.")
            package = self.business.create_delivery_package(product_id)
            self.refresh()
            messagebox.showinfo(
                "Astra AI",
                f"Strona wygenerowana i przeszła automatyczną kontrolę HTML.\nArtefakt: {artifact}\nPaczka: {package}\nStatus: ready — przed klientem wykonaj ręczny przegląd. Niczego nie opublikowano.",
            )
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się wygenerować strony: {type(exc).__name__}: {exc}")
            self.refresh()

    def convert_order_to_lead(self) -> None:
        selected = self.order_list.selection()
        if not selected:
            messagebox.showinfo("Astra AI", "Najpierw wybierz zapytanie z listy.")
            return
        order = self.order_store.get_by_id(selected[0])
        if order is None:
            messagebox.showerror("Astra AI", "Nie znaleziono zapytania. Odśwież listę.")
            return
        if order.get("lead_id"):
            messagebox.showinfo("Astra AI", "To zapytanie jest już połączone z CRM.")
            return
        if not messagebox.askyesno("Przenieś do CRM", "Utworzyć lokalny lead na podstawie tego zapytania?"):
            return
        estimate_min = int(order.get("estimate_min_minor", 0)) // 100
        estimate_max = int(order.get("estimate_max_minor", 0)) // 100
        need = f"{order['service']} / {order['detail']} — styl: {order['style']}, złożoność: {order.get('complexity', 'standard')}, budżet orientacyjny: {estimate_min}–{estimate_max} PLN."
        try:
            requirements = json.loads(order.get("requirements", "{}"))
        except (TypeError, json.JSONDecodeError):
            requirements = {}
        for key, value in requirements.items():
            if value:
                need += f"\n{key}: {value}"
        if order.get("description"):
            need += f"\nOpis: {order['description']}"
        try:
            lead_id = self.business.add_lead(
                order["name"], need, contact=order["email"], estimated_value_minor=0
            )
            if not self.order_store.link_lead(order["id"], lead_id):
                self.business.update_lead(lead_id, "lost", "Duplikat konwersji zapytania; rekord zachowany do ręcznej kontroli.")
                messagebox.showwarning("Astra AI", "Zapytanie zostało już połączone. Sprawdź CRM przed dalszą pracą.")
            else:
                self.business.record_lead_event(lead_id, "order.converted", f"Zapytanie {order['id']} połączono z CRM.")
                messagebox.showinfo("Astra AI", "Utworzono lead w lokalnym CRM. Nie wysłano żadnej wiadomości.")
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Astra AI", f"Nie udało się utworzyć leada: {type(exc).__name__}: {exc}")

    def cloud_login(self) -> None:
        if self.cloud_client is not None:
            self.cloud_logout(silent=True)
        url = self.cloud_url.get().strip()
        if not url:
            messagebox.showwarning("Astra Cloud", "Wpisz adres HTTPS usługi Astra Cloud.")
            return
        email = simpledialog.askstring("Logowanie Astra Cloud", "Adres e-mail:", parent=self.root)
        if email is None:
            return
        password = simpledialog.askstring("Logowanie Astra Cloud", "Hasło:", show="*", parent=self.root)
        if password is None:
            return
        client = None
        try:
            client = AstraCloudClient(url, timeout=10)
            user = client.login(email.strip(), password)
            self.cloud_client = client
            self.cloud_status.configure(text=f"Połączono: {user['email']} • rola: {user['role']} • sesja tylko w pamięci")
            self.cloud_refresh_orders()
        except (ValueError, CloudClientError) as exc:
            if client is not None:
                client.close()
            messagebox.showerror("Astra Cloud", f"Nie udało się połączyć: {exc}")
        except Exception as exc:
            if client is not None:
                client.close()
            messagebox.showerror("Astra Cloud", f"Błąd połączenia: {type(exc).__name__}: {exc}")

    def cloud_refresh_orders(self) -> None:
        if self.cloud_client is None:
            messagebox.showinfo("Astra Cloud", "Najpierw zaloguj się do konta.")
            return
        try:
            orders = self.cloud_client.list_orders()
            self.cloud_order_list.delete(*self.cloud_order_list.get_children())
            for order in orders:
                minimum = int(order.get("estimate_min_minor", 0)) // 100
                maximum = int(order.get("estimate_max_minor", 0)) // 100
                self.cloud_order_list.insert("", "end", iid=str(order["id"]), values=(
                    order.get("name", "—"), order.get("email", "—"),
                    f"{order.get('service', '')} / {order.get('detail', '')}",
                    order.get("status", "—"), f"{minimum}–{maximum} zł",
                    str(order.get("created_at", "—"))[:19],
                ))
            self.cloud_status.configure(text=f"Połączono • pobrano {len(orders)} zapytań. Dane lokalne nie zostały zmienione.")
        except CloudClientError as exc:
            self.cloud_status.configure(text="Sesja chmurowa wymaga ponownego logowania.")
            messagebox.showerror("Astra Cloud", str(exc))
        except Exception as exc:
            messagebox.showerror("Astra Cloud", f"Nie udało się pobrać zapytań: {ErrorHandler.classify(exc).message}")

    def cloud_refresh_messages(self) -> None:
        if self.cloud_client is None:
            return
        selected = self.cloud_order_list.selection()
        if not selected:
            return
        order_id = selected[0]
        try:
            messages = self.cloud_client.list_messages(order_id)
            self.cloud_message_text.configure(state="normal")
            self.cloud_message_text.delete("1.0", "end")
            for item in messages:
                created = str(item.get("created_at", ""))[:19]
                author = str(item.get("author_id", ""))[:8] or "unknown"
                body = item.get("body", "")
                if isinstance(body, str):
                    self.cloud_message_text.insert("end", f"[{created}] {author}:\\n{body}\\n\\n")
            self.cloud_message_text.configure(state="disabled")
        except CloudClientError as exc:
            self.cloud_status.configure(text=f"Nie udało się pobrać wiadomości: {exc}")
        except Exception as exc:
            self.cloud_status.configure(text=f"Błąd pobierania wiadomości: {type(exc).__name__}")

    def cloud_send_message(self) -> None:
        if self.cloud_client is None:
            messagebox.showinfo("Astra Cloud", "Najpierw zaloguj się do konta.")
            return
        selected = self.cloud_order_list.selection()
        if not selected:
            messagebox.showinfo("Astra Cloud", "Najpierw wybierz zapytanie.")
            return
        body = self.cloud_message_input.get()
        if not body.strip():
            messagebox.showinfo("Astra Cloud", "Wpisz treść wiadomości.")
            return
        try:
            self.cloud_client.create_message(selected[0], body)
            self.cloud_message_input.set("")
            self.cloud_refresh_messages()
            self.cloud_status.configure(text="Wiadomość została wysłana do wybranego wątku.")
        except (ValueError, CloudClientError) as exc:
            messagebox.showerror("Astra Cloud", str(exc))
        except Exception as exc:
            messagebox.showerror("Astra Cloud", f"Nie udało się wysłać wiadomości: {type(exc).__name__}")

    def cloud_logout(self, silent: bool = False) -> None:
        client, self.cloud_client = self.cloud_client, None
        if client is None:
            return
        try:
            client.logout()
        except Exception:
            pass
        finally:
            client.close()
            self.cloud_order_list.delete(*self.cloud_order_list.get_children())
            self.cloud_message_text.configure(state="normal")
            self.cloud_message_text.delete("1.0", "end")
            self.cloud_message_text.configure(state="disabled")
            self.cloud_message_input.set("")
            self.cloud_status.configure(text="Wylogowano. Sesja klienta została zamknięta.")
        if not silent:
            messagebox.showinfo("Astra Cloud", "Wylogowano z konta chmurowego.")

    def refresh(self) -> None:
        try:
            health = collect_health()
            enabled = os.getenv("AI_ENABLED", "false").lower() in {"1", "true", "yes"}
            self.status.configure(text="API aktywne konfiguracyjnie" if enabled else "Lokalnie • model API wyłączony")
            self.health_label.configure(text=(
                f"CPU: {health.cpu_percent:.1f}%\nRAM: {health.memory_percent:.1f}%\n"
                f"Dysk: {health.disk_percent:.1f}%\nTryb modelu: "
                f"{'zdalny' if os.getenv('AI_ENABLED', 'false').lower() in {'1','true','yes'} else 'offline'}"
            ))
            from config.model_config import ModelConfig
            config = ModelConfig.from_env()
            state = "włączona" if enabled else "wyłączona"
            budget = os.getenv("AI_MONTHLY_BUDGET_PLN", "30")
            self.model_settings.configure(text=f"Aktywacja: {state}\nProvider: {config.provider}\nModel: {config.model or 'nie wybrano'}\nLimit lokalny: {budget} PLN/miesiąc")
            self.storage_settings.configure(
                text=f"Dane: {self.data_dir}\nWorkspace: {self.workspace_dir}\n"
                     f"Baza zapytań: {get_order_db_path()}\n"
                     "Zmiana lokalizacji: ASTRA_DATA_DIR / ASTRA_WORKSPACE_DIR / ASTRA_ORDER_DB (ścieżki absolutne)."
            )
        except Exception as exc:
            self.health_label.configure(text=f"Nie udało się odczytać stanu: {type(exc).__name__}")
        for tree in (self.task_list, self.job_list, self.lead_list, self.client_list, self.project_list, self.order_list, self.product_list):
            tree.delete(*tree.get_children())
        try:
            for task in self.engine.task_store.list_tasks(limit=100):
                self.task_list.insert("", "end", values=(task.status, task.title, task.created_at))
            for project in self.project_store.list_projects():
                self.project_list.insert(
                    "", "end", iid=project["id"],
                    values=(project["name"], project["description"] or "—", project["workspace_path"], project["created_at"][:19]),
                )
            for job in self.scheduler.list():
                self.job_list.insert(
                    "", "end", iid=job["id"],
                    values=(job["name"], f"{int(job['interval_seconds']) // 60} min",
                            "Tak" if job["enabled"] else "Nie", job["next_run"][:19],
                            job.get("last_error") or "—"),
                )
            for lead in self.business.list_leads():
                self.lead_list.insert("", "end", iid=lead["id"], values=(lead["company"], lead["status"], lead["need"], lead.get("source", "manual")))
            for lead in self.business.list_leads(status="won"):
                self.client_list.insert(
                    "", "end", iid=lead["id"],
                    values=(lead["company"], lead.get("contact") or "—", lead["need"], lead["status"]),
                )
            for order in self.order_store.list_recent(limit=100):
                service = "{} / {}".format(order["service"], order["detail"])
                self.order_list.insert("", "end", iid=order["id"], values=(order["name"], service, order["style"], f"{int(order.get('estimate_min_minor', 0)) // 100}–{int(order.get('estimate_max_minor', 0)) // 100} zł", "Tak" if order.get("attachment_mime") else "—", order["status"], order["created_at"][:19]))
            for product in self.business.list_products():
                self.product_list.insert("", "end", values=(product["status"], product["title"], product["artifact_path"] or "—"))
            self.refresh_treasury()
        except Exception as exc:
            self._write("System", f"Odświeżenie danych nie powiodło się: {type(exc).__name__}: {exc}")

    def _current_finance_month(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m")

    def refresh_treasury(self) -> None:
        preview = self.treasury.preview(self._current_finance_month(), "PLN")
        split, shares = preview["split_bps"], preview["shares_minor"]
        fmt = lambda amount: f"{int(amount) / 100:.2f} zł"
        self.treasury_summary.configure(text=(
            f"Zysk netto zapisany w tym miesiącu: {fmt(preview['net_profit_minor'])}\n"
            f"Podział: właściciel {split['owner'] / 100:.0f}% ({fmt(shares['owner'])}) • "
            f"rezerwa {split['reserve'] / 100:.0f}% ({fmt(shares['reserve'])}) • "
            f"rozwój {split['growth'] / 100:.0f}% ({fmt(shares['growth'])}) • "
            f"operacje {split['operations'] / 100:.0f}% ({fmt(shares['operations'])})\n"
            f"Status: {'miesiąc już rozliczony' if preview['already_allocated'] else 'podgląd — bez zapisu'}"
        ))
        self.treasury_allocations.delete(*self.treasury_allocations.get_children())
        for item in self.treasury.list_allocations(limit=24):
            self.treasury_allocations.insert("", "end", values=(
                item.month, fmt(item.net_profit_minor), fmt(item.shares_minor["owner"]),
                fmt(item.shares_minor["reserve"]), fmt(item.shares_minor["growth"]),
                fmt(item.shares_minor["operations"]),
            ))
        money = self.payment_control.balance("PLN")
        self.payment_summary.configure(text=(
            f"Zaksięgowane wpływy: {fmt(money['income_minor'])} · "
            f"koszty: {fmt(money['expense_minor'])}\n"
            f"Saldo księgowe: {fmt(money['ledger_balance_minor'])} · "
            f"zarezerwowane: {fmt(money['reserved_minor'])} · "
            f"dostępne w rejestrze: {fmt(max(0, money['available_minor']))}\n"
            "Saldo nie jest potwierdzeniem środków na rachunku bankowym."
        ))
        self.payment_requests.delete(*self.payment_requests.get_children())
        status_labels = {
            "pending_guardian_review": "Oczekuje na opiekuna",
            "approved_manual_only": "Zatwierdzona — ręczna płatność",
            "paid": "Rozliczona poza Astrą",
        }
        for item in self.payment_control.list_payouts(limit=50):
            self.payment_requests.insert("", "end", values=(
                status_labels.get(item["status"], item["status"]), fmt(item["amount_minor"]),
                item["destination_label"], item["purpose"],
            ))

    def request_treasury_payout(self) -> None:
        amount = simpledialog.askstring("Wniosek o wypłatę", "Kwota w PLN:", parent=self.root)
        if amount is None:
            return
        destination = simpledialog.askstring(
            "Wniosek o wypłatę", "Opis docelowego rachunku (bez numeru konta):",
            parent=self.root,
        )
        if destination is None:
            return
        purpose = simpledialog.askstring("Wniosek o wypłatę", "Cel wypłaty:", parent=self.root)
        if purpose is None:
            return
        try:
            from decimal import Decimal
            value = Decimal(amount.strip())
            if not value.is_finite() or value <= 0 or value.as_tuple().exponent < -2:
                raise ValueError("Kwota musi być dodatnia i mieć maksymalnie 2 miejsca dziesiętne.")
            minor = int(value * 100)
            payout = self.payment_control.request_payout(minor, "PLN", destination, purpose)
            self.refresh_treasury()
            messagebox.showinfo(
                "Wniosek zapisany",
                "Dyspozycja została dodana do kolejki oczekującej na opiekuna. "
                "Astra nie wykonała przelewu.",
            )
        except (ValueError, TypeError) as exc:
            messagebox.showerror("Wniosek o wypłatę", f"Nie udało się utworzyć dyspozycji: {exc}")

    def add_recurring_treasury_cost(self) -> None:
        name = simpledialog.askstring("Koszt cykliczny", "Nazwa, np. hosting:", parent=self.root)
        if name is None:
            return
        amount = simpledialog.askstring("Koszt cykliczny", "Miesięczna kwota w PLN:", parent=self.root)
        if amount is None:
            return
        due_day = simpledialog.askinteger(
            "Koszt cykliczny", "Dzień miesiąca (1–28):", minvalue=1, maxvalue=28, parent=self.root
        )
        if due_day is None:
            return
        try:
            from decimal import Decimal
            value = Decimal(amount.strip())
            if not value.is_finite() or value <= 0 or value.as_tuple().exponent < -2:
                raise ValueError("Kwota musi być dodatnia i mieć maksymalnie 2 miejsca dziesiętne.")
            self.payment_control.add_recurring_cost(name, int(value * 100), "PLN", due_day)
            self.refresh_treasury()
            messagebox.showinfo(
                "Koszt cykliczny",
                "Zapisano harmonogram. W terminie Astra utworzy dyspozycję do zatwierdzenia, "
                "ale nie opłaci rachunku automatycznie.",
            )
        except (ValueError, TypeError) as exc:
            messagebox.showerror("Koszt cykliczny", f"Nie udało się zapisać harmonogramu: {exc}")

    def queue_treasury_costs(self) -> None:
        try:
            queued = self.payment_control.queue_due_recurring_costs()
            self.refresh_treasury()
            messagebox.showinfo(
                "Koszty projektu",
                f"Utworzono dyspozycji do zatwierdzenia: {len(queued)}. "
                "Nie wykonano żadnego przelewu.",
            )
        except Exception as exc:
            messagebox.showerror("Koszty projektu", f"Nie udało się utworzyć dyspozycji: {exc}")

    def add_finance_entry(self, kind: str) -> None:
        label = "przychód" if kind == "income" else "koszt"
        amount = simpledialog.askstring("Skarbonka Astry", f"Kwota {label} w PLN:", parent=self.root)
        if amount is None:
            return
        category = simpledialog.askstring("Skarbonka Astry", "Kategoria (np. zlecenie, hosting, podatek):", parent=self.root)
        if category is None:
            return
        description = simpledialog.askstring("Skarbonka Astry", "Opis (opcjonalnie):", parent=self.root) or ""
        try:
            self.finance.add_entry(kind, amount, "PLN", category, description)
            self.refresh_treasury()
            messagebox.showinfo("Skarbonka Astry", f"Zapisano {label} w lokalnym rejestrze. Nie wykonano transakcji.")
        except (ValueError, TypeError) as exc:
            messagebox.showerror("Skarbonka Astry", f"Nieprawidłowy wpis: {exc}")

    def preview_treasury(self) -> None:
        try:
            self.refresh_treasury()
            messagebox.showinfo("Skarbonka Astry", "Odświeżono podgląd. Nie zapisano rozliczenia i nie wykonano przelewu.")
        except Exception as exc:
            messagebox.showerror("Skarbonka Astry", f"Nie udało się obliczyć podziału: {type(exc).__name__}: {exc}")

    def edit_treasury_split(self) -> None:
        current = self.treasury.get_split("PLN")
        default = ",".join(str(current[key] // 100) for key in ("owner", "reserve", "growth", "operations"))
        answer = simpledialog.askstring(
            "Podział zysku",
            "Podaj udziały procentowe: właściciel,rezerwa,rozwój,operacje. Suma musi wynosić 100.\nPrzykład: 60,15,15,10",
            initialvalue=default, parent=self.root,
        )
        if answer is None:
            return
        try:
            parts = [int(value.strip()) for value in answer.split(",")]
            if len(parts) != 4:
                raise ValueError("Podaj dokładnie cztery liczby.")
            split = dict(zip(("owner", "reserve", "growth", "operations"), (value * 100 for value in parts)))
            self.treasury.set_split(split, "PLN")
            self.refresh_treasury()
            messagebox.showinfo("Skarbonka Astry", "Zapisano nowy podział. Wcześniejsze rozliczenia pozostają niezmienione.")
        except (ValueError, TypeError) as exc:
            messagebox.showerror("Skarbonka Astry", f"Nieprawidłowy podział: {exc}")

    def allocate_treasury(self) -> None:
        month = self._current_finance_month()
        try:
            preview = self.treasury.preview(month, "PLN")
            if preview["already_allocated"]:
                raise ValueError("Ten miesiąc został już rozliczony.")
            if int(preview["net_profit_minor"]) <= 0:
                raise ValueError("Brak dodatniego zysku netto do podziału.")
            if not messagebox.askyesno(
                "Zapisz rozliczenie",
                f"Zapisać niezmienny podział zysku netto {int(preview['net_profit_minor']) / 100:.2f} zł za {month}?\n"
                "To wyłącznie zapis księgowy. Nie wykona przelewów ani wypłat.",
            ):
                return
            self.treasury.allocate(month, "PLN")
            self.refresh_treasury()
            messagebox.showinfo("Skarbonka Astry", "Zapisano rozliczenie miesiąca. Nie wykonano żadnych transakcji.")
        except Exception as exc:
            messagebox.showerror("Skarbonka Astry", f"Nie można zapisać rozliczenia: {type(exc).__name__}: {exc}")

    def refresh_runtime(self) -> None:
        """Render a bounded, payload-free view of the process-local runtime."""
        try:
            health = self.runtime_controller.health()
            state = "zdrowy" if health.get("healthy") is True else "wymaga uwagi"
            self.runtime_summary.configure(
                text=(
                    f"Stan: {state}\nModuły: {health.get('total', 0)}\n"
                    f"Historia zdarzeń: {health.get('event_history_size', 0)}\n"
                    f"Przyjmowanie zadań: {self._execution_gate_label(health)}"
                )
            )
            module_rows = self.runtime_modules.get_children()
            if module_rows:
                self.runtime_modules.delete(*module_rows)
            for module in health.get("modules", ())[:14]:
                self.runtime_modules.insert(
                    "", "end",
                    values=(
                        module.get("key", "—"), module.get("state", "unknown"),
                        "Tak" if module.get("enabled") else "Nie",
                        module.get("error_code") or "—",
                    ),
                )
            event_rows = self.runtime_events.get_children()
            if event_rows:
                self.runtime_events.delete(*event_rows)
            event_bus = self.runtime_controller.event_bus
            events = event_bus.history(limit=20) if event_bus is not None else ()
            for event in reversed(events):
                self.runtime_events.insert("", "end", values=(event.occurred_at, event.name))
        except Exception as exc:
            self.runtime_summary.configure(text=f"Diagnostyka niedostępna ({type(exc).__name__}).")

    @staticmethod
    def _execution_gate_label(health: dict[str, Any]) -> str:
        labels = {
            "enabled": "aktywne",
            "paused": "wstrzymane",
            "unavailable": "niedostępne",
        }
        return labels.get(health.get("execution_gate_state"), "nieznane")

    def pause_execution(self) -> None:
        engine = getattr(self.scheduler_worker, "engine", None)
        gate = getattr(engine, "execution_gate", None)
        if gate is None:
            messagebox.showerror("Astra AI — wykonywanie", "Brama wykonywania jest niedostępna.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Astra AI — wstrzymanie zadań",
            "Wstrzymać przyjmowanie nowych zadań agentów i automatyzacji? Zadania już wykonywane nie zostaną przerwane.",
            parent=self.root,
        ):
            return
        try:
            gate.set_enabled(False)
            self.refresh_runtime()
            messagebox.showinfo("Astra AI — wykonywanie", "Nowe zadania zostały wstrzymane.", parent=self.root)
        except Exception as exc:
            self.refresh_runtime()
            messagebox.showerror("Astra AI — wykonywanie", f"Nie można zmienić stanu ({type(exc).__name__}).", parent=self.root)

    def resume_execution(self) -> None:
        engine = getattr(self.scheduler_worker, "engine", None)
        gate = getattr(engine, "execution_gate", None)
        if gate is None:
            messagebox.showerror("Astra AI — wykonywanie", "Brama wykonywania jest niedostępna.", parent=self.root)
            return
        confirmation = simpledialog.askstring(
            "Astra AI — wznowienie zadań",
            "Wpisz dokładnie RESUME, aby wznowić nowe zadania:",
            parent=self.root,
        )
        if confirmation != "RESUME":
            return
        try:
            gate.set_enabled(True)
            self.refresh_runtime()
            messagebox.showinfo("Astra AI — wykonywanie", "Przyjmowanie nowych zadań wznowiono.", parent=self.root)
        except Exception as exc:
            self.refresh_runtime()
            messagebox.showerror("Astra AI — wykonywanie", f"Nie można zmienić stanu ({type(exc).__name__}).", parent=self.root)

    def start_runtime_services(self) -> None:
        try:
            started = self.runtime_controller.start()
            self.refresh_runtime()
            messagebox.showinfo(
                "Astra AI — usługi",
                "Usługi uruchomione: " + (", ".join(started) if started else "już działały") + ".",
                parent=self.root,
            )
        except Exception as exc:
            self.refresh_runtime()
            messagebox.showerror(
                "Astra AI — usługi",
                f"Nie udało się uruchomić usług ({type(exc).__name__}).",
                parent=self.root,
            )

    def stop_runtime_services(self) -> None:
        if not messagebox.askyesno(
            "Astra AI — zatrzymanie usług",
            "Zatrzymać lokalne Core, Security i Automation? Możesz je ponownie uruchomić z tej zakładki.",
            parent=self.root,
        ):
            return
        try:
            self.runtime_controller.stop()
            self.refresh_runtime()
            messagebox.showinfo("Astra AI — usługi", "Usługi lokalne zostały zatrzymane.", parent=self.root)
        except Exception as exc:
            self.refresh_runtime()
            messagebox.showwarning(
                "Astra AI — usługi",
                f"Nie można potwierdzić pełnego zatrzymania ({type(exc).__name__}). Sprawdź stan modułów.",
                parent=self.root,
            )

    def close(self) -> None:
        if self.busy and not messagebox.askyesno("Astra AI", "Zadanie jest w toku. Zamknąć okno?"):
            return
        try:
            self.storefront_server.stop()
        except Exception as exc:
            messagebox.showwarning(
                "Astra AI — bezpieczne zamykanie",
                f"Nie można potwierdzić zatrzymania lokalnego serwera ({type(exc).__name__}).\n"
                "Aplikacja pozostaje otwarta, aby umożliwić ponowną próbę.",
                parent=self.root,
            )
            return
        try:
            self.runtime_controller.stop()
        except Exception as exc:
            messagebox.showwarning(
                "Astra AI — bezpieczne zamykanie",
                f"Nie można potwierdzić zatrzymania usług Astry ({type(exc).__name__}).\n"
                "Serwer lokalny jest zatrzymany; aplikacja pozostaje otwarta do odzyskania usług.",
                parent=self.root,
            )
            self.refresh_runtime()
            return
        self.cloud_logout(silent=True)
        self.root.destroy()

def main() -> None:
    root = tk.Tk()
    AstraDesktop(root)
    root.mainloop()


if __name__ == "__main__":
    main()
