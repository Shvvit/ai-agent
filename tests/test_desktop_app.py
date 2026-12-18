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
