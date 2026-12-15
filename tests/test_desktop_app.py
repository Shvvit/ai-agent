from apps.desktop.main import AstraDesktop, main


def test_desktop_entrypoint_is_importable_without_starting_gui():
    assert callable(main)
    assert hasattr(AstraDesktop, "send")
    assert hasattr(AstraDesktop, "refresh")
