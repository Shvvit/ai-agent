from __future__ import annotations


def test_cli_entrypoint_imports_shared_order_database_path():
    from apps.cli import main as cli_module

    assert callable(cli_module.main)
    assert callable(cli_module.get_order_db_path)


def test_cli_backup_has_private_attachment_archive_support():
    from apps.cli import main as cli_module

    assert callable(cli_module.create_backup)
    assert callable(cli_module.create_directory_backup)