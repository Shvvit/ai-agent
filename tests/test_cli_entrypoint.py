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


def _application_spec():
    return {
        "schema_version": 1,
        "language": "pl",
        "title": "CLI demo",
        "description": "Lokalny test generatora aplikacji.",
        "theme": "modern",
        "pages": [
            {"id": "start", "title": "Start", "intro": "Widok startowy.", "sections": []}
        ],
        "cta": {"label": "Kontakt", "href": "#contact"},
    }


def test_cli_build_product_application_from_bounded_workspace_manifest(tmp_path):
    import json
    from business.pipeline import BusinessPipeline
    from apps.cli.main import _build_product_application

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("CLI demo", "Test CLI")
    business.advance_product(product_id)
    business.advance_product(product_id)
    (workspace / "application.json").write_text(json.dumps(_application_spec()), encoding="utf-8")

    class Audit:
        def __init__(self):
            self.events = []

        def append(self, event_type, *, details):
            self.events.append((event_type, details))

    audit = Audit()
    artifact = _build_product_application(business, workspace, product_id, "application.json", audit)
    assert (workspace / artifact).is_file()
    assert audit.events == [("business.static_application_generated", {
        "product_id": product_id, "artifact": artifact,
    })]


def test_cli_application_manifest_reader_rejects_traversal_and_oversize(tmp_path):
    import pytest
    from business.pipeline import BusinessPipeline
    from apps.cli.main import _build_product_application

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("CLI demo", "Test CLI")
    business.advance_product(product_id)
    business.advance_product(product_id)

    class Audit:
        def append(self, event_type, *, details):
            raise AssertionError("Audit must not run when manifest loading fails.")

    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    with pytest.raises(PermissionError):
        _build_product_application(business, workspace, product_id, "../outside.json", Audit())

    (workspace / "large.json").write_text(" " * (64 * 1024 + 1), encoding="utf-8")
    with pytest.raises(ValueError):
        _build_product_application(business, workspace, product_id, "large.json", Audit())


def test_cli_application_manifest_reader_rejects_duplicate_keys_and_deep_json(tmp_path):
    import pytest
    from business.pipeline import BusinessPipeline
    from apps.cli.main import _build_product_application

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("CLI demo", "Test CLI")
    business.advance_product(product_id)
    business.advance_product(product_id)

    class Audit:
        def append(self, event_type, *, details):
            raise AssertionError("Audit must not run when manifest parsing fails.")

    (workspace / "duplicate.json").write_text(
        '{"schema_version":1,"schema_version":1}', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="powtórzone"):
        _build_product_application(business, workspace, product_id, "duplicate.json", Audit())

    (workspace / "malformed.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="nieprawidłowy"):
        _build_product_application(business, workspace, product_id, "malformed.json", Audit())

    deeply_nested = "[" * 10_000 + "0" + "]" * 10_000
    (workspace / "nested.json").write_text(deeply_nested, encoding="utf-8")
    with pytest.raises(ValueError, match="zagnieżdżony"):
        _build_product_application(business, workspace, product_id, "nested.json", Audit())



def test_cli_error_formatter_hides_exception_details():
    from apps.cli.main import _safe_cli_error

    secret_detail = "postgres://private-user:private-password@internal-host/private-db"
    message = _safe_cli_error(RuntimeError(secret_detail))

    assert message == "RuntimeError: Wewnętrzny błąd Astra."
    assert secret_detail not in message
