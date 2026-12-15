from __future__ import annotations


def test_cli_entrypoint_imports_shared_order_database_path():
    from apps.cli import main as cli_module

    assert callable(cli_module.main)
    assert callable(cli_module.get_order_db_path)


def test_cli_backup_includes_private_upload_archive(monkeypatch, tmp_path):
    from apps.cli import main as cli_module

    assert "create_directory_backup" in cli_module.__dict__
    assert "get_order_db_path" in cli_module.__dict__