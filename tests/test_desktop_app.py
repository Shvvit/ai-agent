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
