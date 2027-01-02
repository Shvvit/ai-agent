from __future__ import annotations

import pytest

from core.module_catalog import DEFAULT_MODULE_CATALOG, ModuleCatalog, ModuleDefinition


def test_default_catalog_contains_all_fourteen_product_areas() -> None:
    modules = DEFAULT_MODULE_CATALOG.list_modules()
    assert len(modules) == 14
    assert len({module.key for module in modules}) == 14
    assert {module.key for module in modules} == {
        "core", "ai_gateway", "memory", "agents", "product_factory", "crm",
        "finance", "infrastructure", "security", "automation", "analytics",
        "cloud", "installation", "devex",
    }


def test_catalog_reports_truthful_non_ready_boundaries() -> None:
    assert DEFAULT_MODULE_CATALOG.get("ai_gateway").status == "disabled"
    assert DEFAULT_MODULE_CATALOG.get("memory").status == "partial"
    assert DEFAULT_MODULE_CATALOG.get("cloud").status == "partial"
    assert DEFAULT_MODULE_CATALOG.get("finance").status == "partial"
    summary = DEFAULT_MODULE_CATALOG.readiness_summary()
    assert summary["total"] == 14
    assert summary["ready_local"] == 1
    assert summary["disabled"] == 1
    assert summary["partial"] == 12
    assert summary["fully_ready_percent"] == pytest.approx(7.1)


def test_catalog_serialization_is_json_compatible() -> None:
    data = DEFAULT_MODULE_CATALOG.to_dict()
    assert data["summary"]["total"] == 14
    assert len(data["modules"]) == 14
    assert isinstance(data["modules"][0]["dependencies"], list)


def test_unknown_module_fails_clearly() -> None:
    with pytest.raises(KeyError, match="Nieznany moduł"):
        DEFAULT_MODULE_CATALOG.get("not-a-module")


def test_duplicate_module_key_is_rejected() -> None:
    item = ModuleDefinition("one", "One", "partial", "x", (), ())
    with pytest.raises(ValueError, match="unikalne"):
        ModuleCatalog((item, item))


def test_unknown_dependency_is_rejected() -> None:
    item = ModuleDefinition("one", "One", "partial", "x", (), (), ("missing",))
    with pytest.raises(ValueError, match="nieznane zależności"):
        ModuleCatalog((item,))


def test_dependency_cycles_are_rejected() -> None:
    first = ModuleDefinition("one", "One", "partial", "x", (), (), ("two",))
    second = ModuleDefinition("two", "Two", "partial", "x", (), (), ("one",))
    with pytest.raises(ValueError, match="cykl zależności"):
        ModuleCatalog((first, second))


def test_module_catalog_is_descriptive_and_has_no_activation_api() -> None:
    assert DEFAULT_MODULE_CATALOG.get("ai_gateway").status == "disabled"
    assert not hasattr(DEFAULT_MODULE_CATALOG, "enable")
    assert not hasattr(DEFAULT_MODULE_CATALOG, "start")


def test_analytics_catalog_reports_local_kpi_history_and_remaining_dashboard_gap():
    analytics = DEFAULT_MODULE_CATALOG.get("analytics")
    assert analytics.status == "partial"
    assert any("historia zagregowanych KPI" in item for item in analytics.current_capabilities)
    assert any("miesięczne trendy" in item for item in analytics.current_capabilities)
    assert any("wykresów trendów KPI" in item for item in analytics.known_gaps)


def test_module_catalog_document_matches_code_and_summary():
    from pathlib import Path

    from scripts.check_module_catalog import validate_document

    document = Path("docs/MODULE_CATALOG.md").read_text(encoding="utf-8")
    assert validate_document(document) == []


def test_module_catalog_document_validator_detects_status_and_count_drift():
    from pathlib import Path

    from scripts.check_module_catalog import validate_document

    document = Path("docs/MODULE_CATALOG.md").read_text(encoding="utf-8")
    changed = document.replace("`core` — READY_LOCAL", "`core` — PARTIAL", 1)
    changed = changed.replace("- Moduły: 14", "- Moduły: 15", 1)
    errors = validate_document(changed)
    assert any("status drift for core" in error for error in errors)
    assert any("summary drift for total" in error for error in errors)


def test_module_catalog_cli_reports_drift_with_nonzero_exit(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    document = Path("docs/MODULE_CATALOG.md").read_text(encoding="utf-8")
    changed = document.replace("`core` — READY_LOCAL", "`core` — PARTIAL", 1)
    target = tmp_path / "MODULE_CATALOG.md"
    target.write_text(changed, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "scripts/check_module_catalog.py", "--path", str(target)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "status drift for core" in result.stderr
