from apps.desktop.main import AstraDesktop, main


def test_desktop_entrypoint_is_importable_without_starting_gui():
    assert callable(main)
    assert hasattr(AstraDesktop, "send")
    assert hasattr(AstraDesktop, "refresh")



def test_desktop_exposes_order_to_crm_conversion_action():
    assert hasattr(AstraDesktop, "convert_order_to_lead")



def test_desktop_exposes_local_proposal_and_demo_site_actions():
    assert hasattr(AstraDesktop, "create_proposal")
    assert hasattr(AstraDesktop, "create_demo_site")



def test_desktop_exposes_order_stage_actions():
    assert hasattr(AstraDesktop, "advance_order_status")
    assert hasattr(AstraDesktop, "mark_order_lost")



def test_desktop_exposes_order_detail_view():
    assert hasattr(AstraDesktop, "show_order_details")



def test_desktop_exposes_local_csv_scheduling_controls():
    assert hasattr(AstraDesktop, "schedule_csv_report")
    assert hasattr(AstraDesktop, "toggle_job")



def test_desktop_exposes_project_and_client_views():
    assert hasattr(AstraDesktop, "create_project")


def test_desktop_settings_show_resolved_local_storage_paths():
    import inspect
    assert "storage_settings" in inspect.getsource(AstraDesktop._build)
    assert "ASTRA_DATA_DIR" in inspect.getsource(AstraDesktop.refresh)


def test_desktop_exposes_local_storefront_controls():
    assert hasattr(AstraDesktop, "start_storefront")
    assert hasattr(AstraDesktop, "open_storefront")
    assert hasattr(AstraDesktop, "stop_storefront")


def test_desktop_crm_status_editor_persists_status_and_notes(monkeypatch):
    from apps.desktop import main as desktop_module
    from apps.desktop.main import AstraDesktop

    class LeadList:
        def selection(self):
            return ("lead-1",)

    class Business:
        def __init__(self):
            self.updated = None
        def list_leads(self):
            return [{"id": "lead-1", "company": "Firma", "status": "new", "notes": "stare"}]
        def update_lead(self, lead_id, status, notes):
            self.updated = (lead_id, status, notes)

    app = AstraDesktop.__new__(AstraDesktop)
    app.lead_list = LeadList()
    app.business = Business()
    app.root = object()
    app.refresh = lambda: None
    answers = iter(["qualified", "nowa notatka"])
    monkeypatch.setattr(desktop_module.simpledialog, "askstring", lambda *a, **k: next(answers))
    messages = []
    monkeypatch.setattr(desktop_module.messagebox, "showinfo", lambda *a, **k: messages.append(a))
    app.update_selected_lead()
    assert app.business.updated == ("lead-1", "qualified", "nowa notatka")
    assert messages


def test_desktop_crm_status_editor_rejects_unknown_status(monkeypatch):
    from apps.desktop import main as desktop_module
    from apps.desktop.main import AstraDesktop

    class LeadList:
        def selection(self):
            return ("lead-1",)

    class Business:
        def list_leads(self):
            return [{"id": "lead-1", "company": "Firma", "status": "new", "notes": ""}]
        def update_lead(self, *args):
            raise AssertionError("Invalid status must not reach persistence")

    app = AstraDesktop.__new__(AstraDesktop)
    app.lead_list = LeadList()
    app.business = Business()
    app.root = object()
    monkeypatch.setattr(desktop_module.simpledialog, "askstring", lambda *a, **k: "admin")
    errors = []
    monkeypatch.setattr(desktop_module.messagebox, "showerror", lambda *a, **k: errors.append(a))
    app.update_selected_lead()
    assert errors


def test_desktop_exposes_lead_task_management():
    from apps.desktop.main import AstraDesktop

    assert hasattr(AstraDesktop, "manage_lead_tasks")



def test_desktop_sales_overview_displays_local_pipeline_without_external_actions(monkeypatch):
    from apps.desktop import main as desktop_module
    from apps.desktop.main import AstraDesktop

    class Business:
        def list_leads(self):
            return [{
                "id": "lead-1", "company": "Firma", "need": "Strona",
                "contact": "kontakt@example.test", "source_url": "https://example.test",
                "status": "qualified", "estimated_value_minor": 10000,
            }]

    app = AstraDesktop.__new__(AstraDesktop)
    app.business = Business()
    app.root = object()
    shown = []
    monkeypatch.setattr(desktop_module.messagebox, "showinfo", lambda *args, **kwargs: shown.append(args))
    app.show_sales_overview()
    assert shown
    assert "kompletności danych" in shown[0][1]
    assert "nie wysyła wiadomości" in shown[0][1]



def test_desktop_exposes_project_payment_controls():
    from apps.desktop.main import AstraDesktop

    assert hasattr(AstraDesktop, "request_treasury_payout")
    assert hasattr(AstraDesktop, "add_recurring_treasury_cost")
    assert hasattr(AstraDesktop, "queue_treasury_costs")
    assert hasattr(AstraDesktop, "refresh_treasury")


def test_desktop_runtime_diagnostics_show_modules_and_event_names_without_payloads():
    from types import SimpleNamespace
    from apps.desktop.main import AstraDesktop

    class Widget:
        def __init__(self):
            self.rows = []
            self.text = ""
        def configure(self, *, text):
            self.text = text
        def get_children(self):
            return tuple(range(len(self.rows)))
        def delete(self, *items):
            self.rows = []
        def insert(self, parent, index, values):
            self.rows.append(tuple(values))

    class EventBus:
        def history(self, *, limit):
            assert limit == 20
            return (SimpleNamespace(occurred_at="2026-12-20T10:00:00+00:00", name="task.completed",
                                    payload={"private": "do not render"}),)

    app = AstraDesktop.__new__(AstraDesktop)
    app.runtime_summary = Widget()
    app.runtime_modules = Widget()
    app.runtime_events = Widget()
    app.runtime_controller = SimpleNamespace(
        health=lambda: {"healthy": True, "total": 14, "event_history_size": 1,
                        "modules": [{"key": "automation", "state": "running", "enabled": True, "error_code": None}]},
        event_bus=EventBus(),
    )
    app.refresh_runtime()
    assert "zdrowy" in app.runtime_summary.text
    assert app.runtime_modules.rows == [("automation", "running", "Tak", "—")]
    assert app.runtime_events.rows == [("2026-12-20T10:00:00+00:00", "task.completed")]
    assert "do not render" not in repr(app.runtime_events.rows)


def test_desktop_runtime_diagnostics_handles_unavailable_runtime():
    from types import SimpleNamespace
    from apps.desktop.main import AstraDesktop

    class Widget:
        text = ""
        def configure(self, *, text):
            self.text = text
        def get_children(self):
            return ()
        def delete(self, *items):
            return None
        def insert(self, *args, **kwargs):
            raise AssertionError("No rows expected")

    app = AstraDesktop.__new__(AstraDesktop)
    app.runtime_summary = Widget()
    app.runtime_modules = Widget()
    app.runtime_events = Widget()
    app.runtime_controller = SimpleNamespace(
        health=lambda: (_ for _ in ()).throw(RuntimeError("private diagnostic detail")),
        event_bus=None,
    )
    app.refresh_runtime()
    assert "RuntimeError" in app.runtime_summary.text
    assert "private diagnostic detail" not in app.runtime_summary.text


def test_desktop_exposes_runtime_operations():
    from apps.desktop.main import AstraDesktop

    assert hasattr(AstraDesktop, "refresh_runtime")
    assert hasattr(AstraDesktop, "start_runtime_services")
    assert hasattr(AstraDesktop, "stop_runtime_services")


def test_desktop_runtime_diagnostics_refresh_with_empty_treeviews():
    from types import SimpleNamespace
    from apps.desktop.main import AstraDesktop

    class StrictWidget:
        def __init__(self):
            self.text = ""
        def configure(self, *, text):
            self.text = text
        def get_children(self):
            return ()
        def delete(self, *items):
            if not items:
                raise AssertionError("Treeview.delete requires at least one item")
        def insert(self, *args, **kwargs):
            raise AssertionError("No rows expected")

    app = AstraDesktop.__new__(AstraDesktop)
    app.runtime_summary = StrictWidget()
    app.runtime_modules = StrictWidget()
    app.runtime_events = StrictWidget()
    app.runtime_controller = SimpleNamespace(
        health=lambda: {"healthy": True, "total": 14, "event_history_size": 0, "modules": []},
        event_bus=None,
    )
    app.refresh_runtime()
    assert "zdrowy" in app.runtime_summary.text


def test_desktop_close_stops_http_server_before_runtime_and_destroys_only_after_success(monkeypatch):
    from types import SimpleNamespace
    from apps.desktop import main as desktop_module
    from apps.desktop.main import AstraDesktop

    order = []
    app = AstraDesktop.__new__(AstraDesktop)
    app.busy = False
    app.storefront_server = SimpleNamespace(stop=lambda: order.append("server"))
    app.runtime_controller = SimpleNamespace(stop=lambda: order.append("runtime"))
    app.cloud_logout = lambda silent=False: order.append("logout")
    app.root = SimpleNamespace(destroy=lambda: order.append("destroy"))
    monkeypatch.setattr(desktop_module.messagebox, "showwarning", lambda *a, **k: None)
    app.close()
    assert order == ["server", "runtime", "logout", "destroy"]


def test_desktop_close_keeps_runtime_alive_when_http_server_shutdown_fails(monkeypatch):
    from types import SimpleNamespace
    from apps.desktop import main as desktop_module
    from apps.desktop.main import AstraDesktop

    calls = []
    def fail_server_stop():
        calls.append("server")
        raise TimeoutError("private server detail")

    app = AstraDesktop.__new__(AstraDesktop)
    app.busy = False
    app.storefront_server = SimpleNamespace(stop=fail_server_stop)
    app.runtime_controller = SimpleNamespace(stop=lambda: calls.append("runtime"))
    app.cloud_logout = lambda silent=False: calls.append("logout")
    app.root = SimpleNamespace(destroy=lambda: calls.append("destroy"))
    monkeypatch.setattr(desktop_module.messagebox, "showwarning", lambda *a, **k: None)
    app.close()
    assert calls == ["server"]


def test_desktop_close_keeps_window_open_when_runtime_shutdown_is_uncertain(monkeypatch):
    from types import SimpleNamespace
    from apps.desktop import main as desktop_module
    from apps.desktop.main import AstraDesktop

    calls = []
    def fail_runtime_stop():
        calls.append("runtime")
        raise TimeoutError("private worker detail")

    app = AstraDesktop.__new__(AstraDesktop)
    app.busy = False
    app.storefront_server = SimpleNamespace(stop=lambda: calls.append("server"))
    app.runtime_controller = SimpleNamespace(stop=fail_runtime_stop)
    app.cloud_logout = lambda silent=False: calls.append("logout")
    app.root = SimpleNamespace(destroy=lambda: calls.append("destroy"))
    app.refresh_runtime = lambda: calls.append("refresh")
    monkeypatch.setattr(desktop_module.messagebox, "showwarning", lambda *a, **k: None)
    app.close()
    assert calls == ["server", "runtime", "refresh"]



def test_desktop_background_task_error_hides_private_exception_details():
    from queue import Queue
    from apps.desktop.main import AstraDesktop

    class BrokenEngine:
        def run(self, task):
            raise RuntimeError("postgres://private-user:private-password@internal-host/private-db")

    app = AstraDesktop.__new__(AstraDesktop)
    app.engine = BrokenEngine()
    app.results = Queue()
    app._run_task("safe task")

    kind, (exception_type, message) = app.results.get_nowait()
    assert kind == "error"
    assert exception_type == "RuntimeError"
    assert message == "Wewnętrzny błąd Astra."
    assert "private-password" not in message
