from __future__ import annotations

import hashlib
import json
import zipfile

import pytest

from business.pipeline import BusinessPipeline


def _ready_product(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("Pakiet testowy", "Strona dla lokalnej firmy")
    business.advance_product(product_id)
    business.advance_product(product_id)
    artifact = business.build_static_site(product_id, headline="Test", body="Bezpieczna strona")
    business.advance_product(product_id, qa_notes="Artefakt sprawdzony")
    business.advance_product(product_id, qa_notes="Kontrola gotowa")
    return business, workspace, product_id, artifact


def test_delivery_package_contains_site_handover_and_integrity_manifest(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    relative = business.create_delivery_package(product_id)
    package = workspace / relative
    assert package.is_file()
    with zipfile.ZipFile(package) as archive:
        assert set(archive.namelist()) == {"index.html", "HANDOVER.md", "manifest.json"}
        html = archive.read("index.html")
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["product_id"] == product_id
        assert manifest["qa_passed"] is True
        assert manifest["artifact_sha256"] == hashlib.sha256(html).hexdigest()
        assert "nie została opublikowana" in archive.read("HANDOVER.md").decode("utf-8")
        assert html == (workspace / artifact).read_bytes()


def test_delivery_package_requires_qa_approved_state(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("Nowy", "Jeszcze niegotowy")
    with pytest.raises(PermissionError, match="zatwierdzeniu QA"):
        business.create_delivery_package(product_id)


def test_delivery_package_rejects_artifact_modified_after_qa(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    (workspace / artifact).write_text("<!doctype html><script>bad()</script>", encoding="utf-8")
    with pytest.raises(ValueError, match="zmienił się po QA"):
        business.create_delivery_package(product_id)


def test_delivery_package_rejects_missing_product(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(KeyError):
        business.create_delivery_package("00000000-0000-0000-0000-000000000001")


def test_delivery_package_rejects_invalid_identifier(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(ValueError):
        business.create_delivery_package("../escape")

def test_delivery_package_rechecks_static_qa_even_if_digest_was_rewritten(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    malicious = b"<!doctype html><html lang='pl'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>x</title></head><body><main><h1>x</h1><a href='#x'>x</a><script>bad()</script></main></body></html>"
    (workspace / artifact).write_bytes(malicious)
    import sqlite3
    with sqlite3.connect(tmp_path / "astra.db") as db:
        db.execute("UPDATE products SET artifact_sha256=? WHERE id=?", (hashlib.sha256(malicious).hexdigest(), product_id))
    with pytest.raises(ValueError, match="kontroli QA"):
        business.create_delivery_package(product_id)
