from __future__ import annotations

from contextlib import closing

import os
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

    def recording_reader(path, maximum, label, **kwargs):
        reads.append((maximum, label))
        return original_reader(path, maximum, label, **kwargs)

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
    with closing(sqlite3.connect(tmp_path / "astra.db")) as db, db:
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


def test_delivery_package_v2_enforces_file_count_limit_before_packaging(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    for index in range(128):
        (assets / f"asset-{index:03}.txt").write_bytes(b"x")
    with pytest.raises(ValueError, match="128 plików"):
        business.create_delivery_package_v2(product_id)


def test_delivery_package_v2_allows_nested_manifest_named_asset_without_colliding(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    (assets / "MANIFEST.JSON").write_bytes(b"user-controlled asset")
    package_relative = business.create_delivery_package_v2(product_id)
    package_path = workspace / package_relative
    with zipfile.ZipFile(package_path) as archive:
        assert "assets/MANIFEST.JSON" in archive.namelist()
        assert archive.read("assets/MANIFEST.JSON") == b"user-controlled asset"
    result = business.verify_delivery_package_v2(product_id)
    assert result["passed"] is True


def test_delivery_package_v2_rejects_custom_files_without_approved_html(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)
    approved_html = (workspace / artifact).read_bytes()
    with pytest.raises(ValueError, match="index.html identyczny"):
        business.create_delivery_package_v2(
            product_id,
            {"index.html": b"<!doctype html><html></html>", "notes.txt": b"notes"},
        )
    # A caller cannot mutate the approved source as a side effect of a rejected package.
    assert (workspace / artifact).read_bytes() == approved_html



def test_delivery_package_v2_accepts_empty_assets_directory(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    package_relative = business.create_delivery_package_v2(product_id)
    package_path = workspace / package_relative
    with zipfile.ZipFile(package_path) as archive:
        assert set(archive.namelist()) == {"index.html", "manifest.json"}
        assert archive.read("index.html") == (workspace / "products" / product_id / "index.html").read_bytes()
    result = business.verify_delivery_package_v2(product_id)
    assert result["passed"] is True
    assert result["file_count"] == 1


def test_delivery_package_v2_uses_a_stable_asset_snapshot(tmp_path, monkeypatch):
    import business.delivery_zip as delivery_zip

    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    asset = assets / "site.css"
    original_payload = b"body { color: navy; }"
    changed_payload = b"body { color: red; }"
    asset.write_bytes(original_payload)

    original_builder = delivery_zip.build_delivery_zip

    def mutate_asset_after_snapshot(files):
        # The pipeline has already read the asset into its in-memory package snapshot.
        asset.write_bytes(changed_payload)
        return original_builder(files)

    monkeypatch.setattr(delivery_zip, "build_delivery_zip", mutate_asset_after_snapshot)
    package_relative = business.create_delivery_package_v2(product_id)
    package_path = workspace / package_relative

    with zipfile.ZipFile(package_path) as archive:
        assert archive.read("assets/site.css") == original_payload
    assert asset.read_bytes() == changed_payload
    result = business.verify_delivery_package_v2(product_id)
    assert result["passed"] is True
    assert "assets/site.css" in result["entries"]


def test_delivery_package_v2_preserves_nested_asset_paths_and_bytes(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    nested = assets / "css" / "themes" / "dark"
    nested.mkdir(parents=True)
    payload = b":root { color-scheme: dark; }"
    (nested / "site.css").write_bytes(payload)
    package_relative = business.create_delivery_package_v2(product_id)
    package_path = workspace / package_relative
    with zipfile.ZipFile(package_path) as archive:
        assert "assets/css/themes/dark/site.css" in archive.namelist()
        assert archive.read("assets/css/themes/dark/site.css") == payload
    result = business.verify_delivery_package_v2(product_id)
    assert result["passed"] is True
    assert "assets/css/themes/dark/site.css" in result["entries"]

    
def test_product_assets_listing_returns_sorted_bounded_metadata(tmp_path):
    import hashlib

    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    (assets / "z").mkdir(parents=True)
    (assets / "a").mkdir()
    first = b"body { color: black; }"
    second = b"console.log('safe metadata only');"
    (assets / "z" / "site.css").write_bytes(first)
    (assets / "a" / "app.js").write_bytes(second)

    result = business.list_product_assets(product_id)

    assert [item["path"] for item in result] == ["assets/a/app.js", "assets/z/site.css"]
    assert result == [
        {"path": "assets/a/app.js", "bytes": len(second), "sha256": hashlib.sha256(second).hexdigest()},
        {"path": "assets/z/site.css", "bytes": len(first), "sha256": hashlib.sha256(first).hexdigest()},
    ]


def test_product_assets_listing_returns_empty_for_missing_assets_directory(tmp_path):
    business, _, product_id, _ = _ready_product(tmp_path)
    assert business.list_product_assets(product_id) == []


def test_product_assets_listing_rejects_symlinked_asset(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    target = workspace / "outside.txt"
    target.write_text("must not be read", encoding="utf-8")
    try:
        (assets / "outside.txt").symlink_to(target)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlinks are unavailable: {exc}")

    with pytest.raises(PermissionError, match="symbolicznych"):
        business.list_product_assets(product_id)


def test_product_assets_listing_rejects_unknown_product_and_invalid_id(tmp_path):
    business, _, product_id, _ = _ready_product(tmp_path)
    with pytest.raises(KeyError):
        business.list_product_assets("00000000-0000-4000-8000-000000000000")
    with pytest.raises(ValueError, match="identyfikator"):
        business.list_product_assets("../outside")


def test_product_assets_listing_enforces_file_count_limit(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    for index in range(129):
        (assets / f"{index:03d}.txt").write_bytes(b"x")

    with pytest.raises(ValueError, match="128 plików"):
        business.list_product_assets(product_id)


def test_product_assets_listing_enforces_per_file_size_limit(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    (assets / "oversized.bin").write_bytes(b"x" * (2 * 1024 * 1024 + 1))

    with pytest.raises(ValueError, match="rozmiar"):
        business.list_product_assets(product_id)


def test_delivery_package_v2_rejects_asset_over_per_file_limit(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    (assets / "oversized.bin").write_bytes(b"x" * (2 * 1024 * 1024 + 1))

    with pytest.raises(ValueError, match="rozmiar"):
        business.create_delivery_package_v2(product_id)


def test_delivery_package_v2_rejects_assets_over_total_size_limit(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    for index in range(4):
        (assets / f"asset-{index}.bin").write_bytes(b"x" * (2 * 1024 * 1024))

    with pytest.raises(ValueError, match="Łączny rozmiar zasobów"):
        business.create_delivery_package_v2(product_id)


def test_delivery_package_v2_rejects_nested_asset_symlink(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    nested = assets / "css"
    nested.mkdir(parents=True)
    outside = workspace / "outside"
    outside.mkdir()
    (outside / "secret.css").write_text("private", encoding="utf-8")
    try:
        (nested / "external").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlinks are unavailable: {exc}")

    with pytest.raises(PermissionError, match="symbolicznych"):
        business.create_delivery_package_v2(product_id)


def test_delivery_package_v2_rejects_case_insensitive_asset_collisions(tmp_path):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    first = assets / "Theme.css"
    second = assets / "theme.CSS"
    first.write_bytes(b"body{}")
    second.write_bytes(b"body{color:red}")
    if first.samefile(second):
        pytest.skip("System plików nie pozwala utworzyć dwóch nazw różniących się wielkością liter.")

    with pytest.raises(ValueError, match="wielkością liter"):
        business.list_product_assets(product_id)
    with pytest.raises(ValueError, match="wielkością liter"):
        business.create_delivery_package_v2(product_id)


def test_delivery_package_v2_rejects_special_asset_files(tmp_path):
    import os

    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO special files are unavailable on this platform")
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    os.mkfifo(assets / "stream.pipe")

    with pytest.raises(ValueError, match="obiekt niebędący zwykłym plikiem"):
        business.create_delivery_package_v2(product_id)


def test_product_factory_end_to_end_create_qa_package_verify_and_approve_delivery(tmp_path):
    business, workspace, product_id, artifact = _ready_product(tmp_path)

    assert business.list_products()[0]["status"] == "ready"
    assert (workspace / artifact).is_file()
    assert inspect_static_html(workspace / artifact)["passed"]

    package_path = business.create_delivery_package_v2(product_id)
    verification = business.verify_delivery_package_v2(product_id)
    assert verification["passed"] is True
    assert verification["product_id"] == product_id
    assert (workspace / package_path).is_file()
    assert "index.html" in verification["entries"]
    assert verification["entries"] == ["index.html"]
    assert verification["schema_version"] == 2
    assert verification["file_count"] == 1
    assert verification["total_bytes"] > 0

    with pytest.raises(PermissionError):
        business.advance_product(product_id)
    assert business.advance_product(product_id, approved_delivery=True) == "delivered"
    assert business.verify_delivery_package_v2(product_id)["passed"] is True


def _relative_luminance(hex_color):
    channels = [int(hex_color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(first, second):
    light, dark = sorted((_relative_luminance(first), _relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@pytest.mark.parametrize("style", ["modern", "elegant", "bold", "friendly"])
def test_static_site_cta_colors_meet_wcag_aa_and_have_keyboard_focus(tmp_path, style):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    product_id = business.create_product("Demo", "Description")
    business.advance_product(product_id)
    business.advance_product(product_id)
    relative = business.build_static_site(
        product_id, headline="Dostępna strona", body="Treść demonstracyjna", style=style
    )
    html_text = (tmp_path / "workspace" / relative).read_text(encoding="utf-8")
    import re
    match = re.search(r"--accent:(#[0-9a-fA-F]{6})", html_text)
    assert match is not None
    assert _contrast_ratio(match.group(1), "#ffffff") >= 4.5
    assert "a:focus-visible" in html_text
    assert "outline-offset:4px" in html_text

@pytest.mark.parametrize("operation", ["list", "package"])
def test_product_assets_rejects_excessive_empty_directory_trees(tmp_path, operation):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    for index in range(512):
        (assets / f"empty-{index:03d}").mkdir()

    with pytest.raises(ValueError, match="512 katalogów"):
        if operation == "list":
            business.list_product_assets(product_id)
        else:
            business.create_delivery_package_v2(product_id)


@pytest.mark.parametrize("operation", ["list", "package"])
def test_product_assets_rejects_excessive_directory_depth(tmp_path, operation):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    nested = assets
    for index in range(17):
        nested = nested / f"level-{index:02d}"
        nested.mkdir(parents=True, exist_ok=True)

    with pytest.raises(ValueError, match="maksymalną głębokość 16"):
        if operation == "list":
            business.list_product_assets(product_id)
        else:
            business.create_delivery_package_v2(product_id)


@pytest.mark.parametrize("operation", ["list", "package"])
def test_product_assets_rejects_excessive_directory_entries(tmp_path, operation):
    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    for index in range(641):
        (assets / f"entry-{index:03d}.txt").write_bytes(b"x")

    with pytest.raises(ValueError, match="640 wpisów"):
        if operation == "list":
            business.list_product_assets(product_id)
        else:
            business.create_delivery_package_v2(product_id)


@pytest.mark.skipif(os.name != "posix", reason="Descriptor-relative traversal is POSIX-only")
def test_product_assets_rejects_directory_replaced_by_symlink_after_stat(tmp_path, monkeypatch):
    import business.pipeline as pipeline_module

    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    nested = assets / "nested"
    nested.mkdir(parents=True)
    (nested / "site.css").write_text("body{}", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.css").write_text("private", encoding="utf-8")
    original_stat = os.stat
    swapped = False

    def racing_stat(path, *args, **kwargs):
        nonlocal swapped
        result = original_stat(path, *args, **kwargs)
        if path == "nested" and kwargs.get("dir_fd") is not None and not swapped:
            swapped = True
            os.rename(nested, assets / "nested-original")
            os.symlink(outside, nested, target_is_directory=True)
        return result

    monkeypatch.setattr(pipeline_module.os, "stat", racing_stat)
    monkeypatch.setattr(pipeline_module.os, "supports_dir_fd", set(os.supports_dir_fd) | {racing_stat})
    with pytest.raises(PermissionError, match="symbolicznym"):
        business.list_product_assets(product_id)
    assert swapped is True


@pytest.mark.skipif(os.name != "posix", reason="Descriptor-relative traversal is POSIX-only")
def test_product_assets_rejects_file_replaced_by_symlink_after_stat(tmp_path, monkeypatch):
    import business.pipeline as pipeline_module

    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir(parents=True)
    asset = assets / "site.css"
    asset.write_text("body{}", encoding="utf-8")
    outside = tmp_path / "secret.css"
    outside.write_text("private", encoding="utf-8")
    original_stat = os.stat
    swapped = False

    def racing_stat(path, *args, **kwargs):
        nonlocal swapped
        result = original_stat(path, *args, **kwargs)
        if path == "site.css" and kwargs.get("dir_fd") is not None and not swapped:
            swapped = True
            os.rename(asset, assets / "site-original.css")
            os.symlink(outside, asset)
        return result

    monkeypatch.setattr(pipeline_module.os, "stat", racing_stat)
    monkeypatch.setattr(pipeline_module.os, "supports_dir_fd", set(os.supports_dir_fd) | {racing_stat})
    with pytest.raises(PermissionError, match="symbolicznym"):
        business.list_product_assets(product_id)
    assert swapped is True


@pytest.mark.skipif(os.name != "posix", reason="Descriptor-relative traversal is POSIX-only")
def test_product_assets_rejects_directory_replaced_by_another_directory_after_stat(tmp_path, monkeypatch):
    import business.pipeline as pipeline_module

    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    nested = assets / "nested"
    nested.mkdir(parents=True)
    (nested / "site.css").write_text("body{}", encoding="utf-8")
    replacement = tmp_path / "replacement"
    replacement.mkdir()
    (replacement / "secret.css").write_text("private", encoding="utf-8")
    original_stat = os.stat
    swapped = False
    nested_stat_calls = 0

    def racing_stat(path, *args, **kwargs):
        nonlocal swapped, nested_stat_calls
        result = original_stat(path, *args, **kwargs)
        if path == "nested" and kwargs.get("dir_fd") is not None:
            nested_stat_calls += 1
            if nested_stat_calls == 2 and not swapped:
                swapped = True
                os.rename(nested, assets / "nested-original")
                os.rename(replacement, nested)
        return result

    monkeypatch.setattr(pipeline_module.os, "stat", racing_stat)
    monkeypatch.setattr(pipeline_module.os, "supports_dir_fd", set(os.supports_dir_fd) | {racing_stat})
    with pytest.raises(ValueError, match="zmienił się podczas otwierania"):
        business.list_product_assets(product_id)
    assert swapped is True


@pytest.mark.skipif(os.name != "posix", reason="Descriptor-relative traversal is POSIX-only")
def test_open_child_directory_closes_fd_when_identity_check_fails(tmp_path, monkeypatch):
    import business.pipeline as pipeline_module

    child = tmp_path / "child"
    child.mkdir()
    parent_fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    original_open = os.open
    original_fstat = os.fstat
    opened_fds = []

    def recording_open(path, flags, *args, **kwargs):
        descriptor = original_open(path, flags, *args, **kwargs)
        if path == "child" and kwargs.get("dir_fd") == parent_fd:
            opened_fds.append(descriptor)
        return descriptor

    def failing_fstat(descriptor):
        if descriptor in opened_fds:
            raise OSError("simulated fstat failure")
        return original_fstat(descriptor)

    monkeypatch.setattr(pipeline_module.os, "open", recording_open)
    monkeypatch.setattr(pipeline_module.os, "fstat", failing_fstat)
    try:
        with pytest.raises(ValueError, match="Nie można bezpiecznie otworzyć"):
            pipeline_module._open_child_directory(parent_fd, "child", "katalog testowy")
        assert len(opened_fds) == 1
        with pytest.raises(OSError):
            original_fstat(opened_fds[0])
    finally:
        os.close(parent_fd)


def test_product_assets_path_compatibility_fallback_preserves_listing_and_packages(tmp_path, monkeypatch):
    import business.pipeline as pipeline_module

    business, workspace, product_id, _ = _ready_product(tmp_path)
    assets = workspace / "products" / product_id / "assets"
    assets.mkdir()
    (assets / "b.css").write_text("b{}", encoding="utf-8")
    (assets / "a.css").write_text("a{}", encoding="utf-8")
    monkeypatch.setattr(pipeline_module.os, "supports_dir_fd", set(os.supports_dir_fd) - {os.stat})

    listed = business.list_product_assets(product_id)
    assert [item["path"] for item in listed] == ["assets/a.css", "assets/b.css"]
    package_relative = business.create_delivery_package_v2(product_id)
    with zipfile.ZipFile(workspace / package_relative) as archive:
        assert archive.read("assets/a.css") == b"a{}"
        assert archive.read("assets/b.css") == b"b{}"



@pytest.mark.skipif(os.name != "nt", reason="Windows handle/reparse-point checks are Windows-specific.")
def test_windows_handle_reader_rejects_final_file_reparse_point(tmp_path):
    from business.pipeline import _read_bounded_regular_file

    product_root = tmp_path / "product"
    product_root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside secret", encoding="utf-8")
    link = product_root / "asset.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Windows symlink creation is not available.")
    with pytest.raises(PermissionError, match="punkt ponownej analizy"):
        _read_bounded_regular_file(
            link, 1024, "asset", allowed_root=product_root, trusted_root=tmp_path
        )


@pytest.mark.skipif(os.name != "nt", reason="Windows handle/reparse-point checks are Windows-specific.")
def test_windows_handle_reader_rejects_parent_reparse_escape(tmp_path):
    from business.pipeline import _read_bounded_regular_file

    product_root = tmp_path / "product"
    product_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("outside secret", encoding="utf-8")
    link_dir = product_root / "assets"
    try:
        link_dir.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Windows directory symlink creation is not available.")
    with pytest.raises(PermissionError, match="poza katalog produktu"):
        _read_bounded_regular_file(
            link_dir / "secret.txt", 1024, "asset", allowed_root=product_root, trusted_root=tmp_path
        )


@pytest.mark.skipif(os.name != "nt", reason="Windows handle reader is Windows-specific.")
def test_windows_handle_reader_accepts_regular_file_and_checks_size(tmp_path):
    from business.pipeline import _read_bounded_regular_file

    product_root = tmp_path / "product"
    product_root.mkdir()
    regular = product_root / "index.html"
    regular.write_bytes(b"<html>safe</html>")
    assert _read_bounded_regular_file(
        regular, 1024, "artifact", allowed_root=product_root, trusted_root=tmp_path
    ) == b"<html>safe</html>"
    with pytest.raises(ValueError, match="rozmiar"):
        _read_bounded_regular_file(
            regular, 4, "artifact", allowed_root=product_root, trusted_root=tmp_path
        )



@pytest.mark.skipif(os.name != "nt", reason="Windows handle/reparse-point checks are Windows-specific.")
def test_windows_handle_reader_rejects_reparse_product_root(tmp_path):
    from business.pipeline import _read_bounded_regular_file

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "index.html").write_text("<html>outside</html>", encoding="utf-8")
    product_root = tmp_path / "product-link"
    try:
        product_root.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Windows directory symlink creation is not available.")
    with pytest.raises(PermissionError, match="punkt ponownej analizy"):
        _read_bounded_regular_file(
            product_root / "index.html", 1024, "artifact",
            allowed_root=product_root, trusted_root=tmp_path,
        )


@pytest.mark.skipif(os.name != "nt", reason="Windows junction/reparse-point checks are Windows-specific.")
def test_windows_asset_traversal_rejects_directory_reparse_point(tmp_path):
    from business.pipeline import _iter_bounded_asset_files_path

    product_root = tmp_path / "product"
    assets = product_root / "assets"
    assets.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("outside secret", encoding="utf-8")
    junction = assets / "external"
    try:
        junction.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Windows directory symlink/junction creation is not available.")
    with pytest.raises(PermissionError, match="dowiązań|punktów ponownej analizy"):
        list(_iter_bounded_asset_files_path(assets, product_root))


def test_product_assets_rejects_hardlinked_file(tmp_path):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    product_id = business.create_product("Hardlink test", "Description")
    assets = tmp_path / "workspace" / "products" / product_id / "assets"
    assets.mkdir(parents=True)
    outside = tmp_path / "outside-secret.txt"
    outside.write_text("must not be imported through a hard link", encoding="utf-8")
    try:
        os.link(outside, assets / "linked.txt")
    except (OSError, NotImplementedError):
        pytest.skip("Hard links are unavailable on this filesystem.")
    with pytest.raises(PermissionError, match="wielu dowiązań"):
        business.list_product_assets(product_id)


@pytest.mark.skipif(os.name != "nt", reason="Windows handle-relative enumeration test.")
def test_windows_handle_enumerator_rejects_junction_escape(tmp_path):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    product_id = business.create_product("Handle enumeration", "Description")
    assets = tmp_path / "workspace" / "products" / product_id / "assets"
    assets.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("outside", encoding="utf-8")
    junction = assets / "external"
    try:
        junction.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Windows junction creation is unavailable.")
    with pytest.raises(PermissionError, match="punktów ponownej analizy"):
        business.list_product_assets(product_id)


@pytest.mark.skipif(os.name != "nt", reason="Windows handle-relative enumeration race test.")
def test_windows_asset_traversal_pins_nested_directory_during_enumeration(tmp_path, monkeypatch):
    from pathlib import Path
    import business.pipeline as pipeline_module

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("Pinned directory", "Race test")
    product_root = workspace / "products" / product_id
    assets = product_root / "assets"
    nested = assets / "nested"
    nested.mkdir(parents=True)
    target = nested / "data.txt"
    target.write_text("pinned", encoding="utf-8")
    moved = assets / "nested-moved"
    original_reader = pipeline_module._read_bounded_regular_file_windows
    rename_attempts = []

    def attempt_parent_swap(path, *args, **kwargs):
        if Path(path) == target and not rename_attempts:
            with pytest.raises(OSError):
                os.rename(nested, moved)
            rename_attempts.append(True)
        return original_reader(path, *args, **kwargs)

    monkeypatch.setattr(pipeline_module, "_read_bounded_regular_file_windows", attempt_parent_swap)
    business.list_product_assets(product_id)

    assert rename_attempts == [True]
    assert nested.is_dir()
    assert target.read_text(encoding="utf-8") == "pinned"
    assert not moved.exists()
