from __future__ import annotations

import hashlib
import json
import stat
import zipfile

import pytest

from business.pipeline import BusinessPipeline
from business.quality import inspect_static_html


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



def test_product_qa_transitions_use_bounded_file_reads(tmp_path, monkeypatch):
    import business.pipeline as pipeline_module

    original_reader = pipeline_module._read_bounded_regular_file
    reads = []

    def recording_reader(path, maximum, label):
        reads.append((maximum, label))
        return original_reader(path, maximum, label)

    monkeypatch.setattr(pipeline_module, "_read_bounded_regular_file", recording_reader)
    business, _, product_id, _ = _ready_product(tmp_path)
    assert [entry[0] for entry in reads] == [2 * 1024 * 1024, 2 * 1024 * 1024]
    reads.clear()

    assert business.advance_product(product_id, approved_delivery=True) == "delivered"
    assert [entry[0] for entry in reads] == [2 * 1024 * 1024, 2 * 1024 * 1024]
    assert all(label == "artefakt produktu" for _, label in reads)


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



def test_static_site_generator_supports_styles_services_and_escapes_content(tmp_path):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    product_id = business.create_product("Demo", "Description")
    business.advance_product(product_id)
    business.advance_product(product_id)
    relative = business.build_static_site(
        product_id,
        headline="<Oferta & strona>",
        body="Opis <bezpieczny>",
        style="elegant",
        services=["Strony internetowe", "Automatyzacje <B2B>"],
    )
    html_text = (tmp_path / "workspace" / relative).read_text(encoding="utf-8")
    assert "lang=\"pl\"" in html_text
    assert "--accent:#8a6741" in html_text
    assert "&lt;Oferta &amp; strona&gt;" in html_text
    assert "&lt;bezpieczny&gt;" in html_text
    assert "Strony internetowe" in html_text
    assert "Automatyzacje &lt;B2B&gt;" in html_text
    assert "<script" not in html_text.lower()
    assert inspect_static_html(tmp_path / "workspace" / relative)["passed"] is True


def test_static_site_generator_rejects_unknown_style_and_unbounded_services(tmp_path):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    product_id = business.create_product("Demo", "Description")
    business.advance_product(product_id)
    business.advance_product(product_id)
    with pytest.raises(ValueError):
        business.build_static_site(product_id, headline="Title", body="Body", style="custom")
    with pytest.raises(ValueError):
        business.build_static_site(product_id, headline="Title", body="Body", services=["x"] * 11)


def test_delivery_package_verifier_accepts_valid_package_and_reports_integrity(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    package_path = business.create_delivery_package(product_id)
    result = business.verify_delivery_package(product_id)
    assert result["passed"] is True
    assert result["package_path"] == package_path
    assert result["artifact_bytes"] > 0
    assert result["entries"] == ["index.html", "HANDOVER.md", "manifest.json"]


def test_delivery_package_verifier_rejects_tampered_manifest(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    package_path = workspace / business.create_delivery_package(product_id)
    with zipfile.ZipFile(package_path, "r") as source:
        entries = {name: source.read(name) for name in source.namelist()}
    manifest = json.loads(entries["manifest.json"])
    manifest["artifact_sha256"] = "0" * 64
    entries["manifest.json"] = json.dumps(manifest).encode("utf-8")
    with zipfile.ZipFile(package_path, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    with pytest.raises(ValueError, match="Manifest"):
        business.verify_delivery_package(product_id)


def test_delivery_package_verifier_rejects_unexpected_entries_and_duplicates(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    package_path = workspace / business.create_delivery_package(product_id)
    with zipfile.ZipFile(package_path, "a") as archive:
        archive.writestr("../outside.txt", b"no extraction allowed")
    with pytest.raises(ValueError, match="dokładnie trzy"):
        business.verify_delivery_package(product_id)


def test_delivery_package_verifier_rejects_package_symlink_and_missing_package(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    package_path = workspace / business.create_delivery_package(product_id)
    package_path.unlink()
    with pytest.raises(ValueError, match="Paczka nie istnieje"):
        business.verify_delivery_package(product_id)
    package_path.symlink_to(workspace / "missing.zip")
    with pytest.raises(PermissionError, match="dowiązania symboliczne"):
        business.verify_delivery_package(product_id)


def test_delivery_package_verifier_requires_qa_and_valid_identifier(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("Nowy", "Jeszcze niegotowy")
    with pytest.raises(PermissionError, match="zatwierdzeniu QA"):
        business.verify_delivery_package(product_id)
    with pytest.raises(ValueError):
        business.verify_delivery_package("../escape")


def test_delivery_package_verifier_rejects_unix_symlink_entry(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    package_path = workspace / business.create_delivery_package(product_id)
    with zipfile.ZipFile(package_path, "r") as source:
        entries = {name: source.read(name) for name in source.namelist()}
    with zipfile.ZipFile(package_path, "w") as archive:
        for name, content in entries.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = ((stat.S_IFLNK | 0o777) << 16) if name == "index.html" else ((stat.S_IFREG | 0o600) << 16)
            archive.writestr(info, content)
    with pytest.raises(ValueError, match="dowiązanie symboliczne lub plik specjalny"):
        business.verify_delivery_package(product_id)


def test_delivery_package_verifier_rejects_unsupported_compression(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    package_path = workspace / business.create_delivery_package(product_id)
    with zipfile.ZipFile(package_path, "r") as source:
        entries = {name: source.read(name) for name in source.namelist()}
    with zipfile.ZipFile(package_path, "w", compression=zipfile.ZIP_LZMA) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    with pytest.raises(ValueError, match="nieobsługiwanej metody kompresji"):
        business.verify_delivery_package(product_id)


def test_delivery_package_creation_rejects_artifact_symlink(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    artifact_path = workspace / artifact
    original = artifact_path.read_bytes()
    artifact_path.unlink()
    outside = tmp_path / "outside.html"
    outside.write_bytes(original)
    artifact_path.symlink_to(outside)
    with pytest.raises(PermissionError, match="dowiązania symboliczne"):
        business.create_delivery_package(product_id)


def test_delivery_package_verifier_rejects_artifact_symlink(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    artifact_path = workspace / artifact
    original = artifact_path.read_bytes()
    artifact_path.unlink()
    outside = tmp_path / "outside.html"
    outside.write_bytes(original)
    artifact_path.symlink_to(outside)
    with pytest.raises(PermissionError, match="dowiązania symboliczne"):
        business.verify_delivery_package(product_id)


def test_delivery_package_v2_round_trip_and_v1_compatibility(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    source = (workspace / artifact).read_bytes()
    package_v2 = business.create_delivery_package_v2(product_id, {
        "index.html": source, "assets/site.css": b"body { color: #222; }",
        "assets/site.js": b"document.documentElement.dataset.ready = 'yes';",
    })
    report = business.verify_delivery_package_v2(product_id)
    assert report["passed"] is True
    assert report["schema_version"] == 2
    assert report["entries"] == ["assets/site.css", "assets/site.js", "index.html"]
    assert report["package_path"] == package_v2
    assert (workspace / package_v2).is_file()
    package_v1 = business.create_delivery_package(product_id)
    assert package_v1.endswith("delivery-package.zip")
    assert business.verify_delivery_package(product_id)["passed"] is True


def test_delivery_package_v2_requires_approved_index_html(tmp_path):
    business, _, product_id, _ = _ready_product(tmp_path)
    with pytest.raises(ValueError, match="index.html"):
        business.create_delivery_package_v2(product_id, {"index.html": b"<html>not approved</html>"})
    with pytest.raises(ValueError, match="index.html"):
        business.create_delivery_package_v2(product_id, {"assets/site.css": b"body{}"})


def test_delivery_package_v2_rejects_modified_approved_artifact(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    (workspace / artifact).write_text("<!doctype html><script>bad()</script>", encoding="utf-8")
    with pytest.raises(ValueError, match="zmienił się po QA"):
        business.create_delivery_package_v2(product_id)


def test_delivery_package_v2_verifier_rejects_tampered_asset(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    source = (workspace / artifact).read_bytes()
    relative = business.create_delivery_package_v2(product_id, {
        "index.html": source, "assets/site.css": b"body { color: black; }",
    })
    package = workspace / relative
    with zipfile.ZipFile(package, "r") as original:
        entries = {name: original.read(name) for name in original.namelist()}
    entries["assets/site.css"] = b"body { color: red; }"
    with zipfile.ZipFile(package, "w") as changed:
        for name, content in entries.items():
            changed.writestr(name, content)
    with pytest.raises(ValueError, match="Manifest"):
        business.verify_delivery_package_v2(product_id)


def test_delivery_package_v2_verifier_rejects_missing_package_and_invalid_id(tmp_path):
    business, _, product_id, _ = _ready_product(tmp_path)
    with pytest.raises(ValueError, match="Paczka v2 nie istnieje"):
        business.verify_delivery_package_v2(product_id)
    with pytest.raises(ValueError):
        business.verify_delivery_package_v2("../escape")


def test_delivery_package_v2_collects_workspace_assets_without_following_symlinks(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    (assets / "site.css").write_bytes(b"body { color: #123; }")
    nested = assets / "js"
    nested.mkdir()
    (nested / "app.js").write_bytes(b"document.documentElement.dataset.ready = '1';")
    relative = business.create_delivery_package_v2(product_id)
    report = business.verify_delivery_package_v2(product_id)
    assert report["entries"] == ["assets/js/app.js", "assets/site.css", "index.html"]
    assert report["package_path"] == relative


def test_delivery_package_v2_rejects_symlinked_asset_directory(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    outside = tmp_path / "outside-assets"
    outside.mkdir()
    (outside / "secret.txt").write_text("do not package", encoding="utf-8")
    assets = workspace / "products" / product_id / "assets"
    assets.symlink_to(outside, target_is_directory=True)
    with pytest.raises(PermissionError, match="dowiązaniem"):
        business.create_delivery_package_v2(product_id)
