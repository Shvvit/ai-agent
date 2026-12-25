from __future__ import annotations


def test_cli_entrypoint_imports_shared_order_database_path():
    from apps.cli import main as cli_module

    assert callable(cli_module.main)
    assert callable(cli_module.get_order_db_path)


def test_cli_backup_has_private_attachment_archive_support():
    from apps.cli import main as cli_module

    assert callable(cli_module.create_backup)
    assert callable(cli_module.create_directory_backup)

def test_modules_command_summary_is_honest(capsys):
    from apps.cli.main import _print_modules

    _print_modules()
    output = capsys.readouterr().out
    assert "Moduły Astra: 14" in output
    assert "AI Gateway" in output and "WYŁĄCZONY" in output
    assert "Pamięć i wiedza" in output and "CZĘŚCIOWY" in output
    assert "Astra Core" in output and "LOKALNIE GOTOWY" in output
