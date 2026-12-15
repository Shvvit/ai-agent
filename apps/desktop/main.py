from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from agents.base import ModelNotConfiguredError
from business.pipeline import BusinessPipeline
from core.engine import AgentEngine
from core.health import collect_health


class AstraDesktop:
    """Small, offline-first Tk desktop shell around the existing Astra services."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Astra AI")
        self.root.geometry("980x680")
        self.root.minsize(760, 520)
        self.engine = AgentEngine()
        self.business = BusinessPipeline()
        self.results: queue.Queue[tuple[str, Any]] = queue.Queue(maxsize=20)
        self.busy = False
        self._build()
        self.refresh()
        self.root.after(150, self._drain_results)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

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
        self.transcript = tk.Text(chat, wrap="word", state="disabled", height=20)
        self.transcript.pack(fill="both", expand=True)
        compose = ttk.Frame(chat)
        compose.pack(fill="x", pady=(10, 0))
        self.prompt = tk.Text(compose, height=3, wrap="word")
        self.prompt.pack(side="left", fill="x", expand=True)
        self.send_button = ttk.Button(compose, text="Wyślij zadanie", command=self.send)
        self.send_button.pack(side="left", padx=(10, 0))
        self._write("Astra", "Witaj. Dane i zadania są przechowywane lokalnie. Model zdalny jest wyłączony, dopóki samodzielnie go nie skonfigurujesz.")

        tasks = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(tasks, text="Zadania")
        self.task_list = self._list_view(tasks, ("status", "title", "created"), (110, 500, 180))

        leads = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(leads, text="CRM")
        self.lead_list = self._list_view(leads, ("firma", "status", "potrzeba"), (220, 120, 450))

        products = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(products, text="Produkty")
        self.product_list = self._list_view(products, ("status", "produkt", "artefakt"), (120, 280, 390))

        system = ttk.Frame(self.tabs, padding=14)
        self.tabs.add(system, text="System")
        self.health_label = ttk.Label(system, text="Odczyt stanu systemu…", justify="left")
        self.health_label.pack(anchor="w")
        ttk.Label(system, text="Ustawienia modelu (odczyt):").pack(anchor="w", pady=(16, 4))
        self.model_settings = ttk.Label(system, text="", justify="left")
        self.model_settings.pack(anchor="w")
        ttk.Label(system, text="Klucze API konfiguruj poza aplikacją. Panel ich nie wyświetla ani nie zapisuje.").pack(anchor="w", pady=(8, 0))
        ttk.Label(system, text="Astra nie wysyła ofert, nie publikuje i nie wykonuje płatności.").pack(anchor="w")
        ttk.Button(system, text="Odśwież dane", command=self.refresh).pack(anchor="w", pady=16)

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
            self.results.put(("error", (type(exc).__name__, str(exc))))

    def _drain_results(self) -> None:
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
        except Exception as exc:
            self.health_label.configure(text=f"Nie udało się odczytać stanu: {type(exc).__name__}")
        for tree in (self.task_list, self.lead_list, self.product_list):
            tree.delete(*tree.get_children())
        try:
            for task in self.engine.task_store.list_tasks(limit=100):
                self.task_list.insert("", "end", values=(task.status, task.title, task.created_at))
            for lead in self.business.list_leads():
                self.lead_list.insert("", "end", values=(lead["company"], lead["status"], lead["need"]))
            for product in self.business.list_products():
                self.product_list.insert("", "end", values=(product["status"], product["title"], product["artifact_path"] or "—"))
        except Exception as exc:
            self._write("System", f"Odświeżenie danych nie powiodło się: {type(exc).__name__}: {exc}")

    def close(self) -> None:
        if self.busy and not messagebox.askyesno("Astra AI", "Zadanie jest w toku. Zamknąć okno?"):
            return
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    AstraDesktop(root)
    root.mainloop()


if __name__ == "__main__":
    main()
