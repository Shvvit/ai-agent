from __future__ import annotations

import json
import zipfile

from scripts.build_demo_product import build_demo_product


def test_demo_product_script_builds_a_verified_portable_package(tmp_path):
    output = tmp_path / "dist" / "astra-demo-product.zip"
    result = build_demo_product(output)

    assert result["verified"] is True
    assert result["bytes"] > 0
    assert len(result["sha256"]) == 64
    assert output.is_file()
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {"index.html", "assets/application-manifest.json", "manifest.json"}
        manifest = json.loads(archive.read("manifest.json"))
        app_manifest_bytes = archive.read("assets/application-manifest.json")
        app_manifest = json.loads(app_manifest_bytes)
        html = archive.read("index.html").decode("utf-8")
    assert manifest["schema_version"] == 2
    assert manifest["total_bytes"] == len(html.encode("utf-8")) + len(app_manifest_bytes)
    assert manifest["files"] == [
        {
            "path": "assets/application-manifest.json",
            "size": len(app_manifest_bytes),
            "sha256": __import__("hashlib").sha256(app_manifest_bytes).hexdigest(),
        },
        {
            "path": "index.html",
            "size": len(html.encode("utf-8")),
            "sha256": __import__("hashlib").sha256(html.encode("utf-8")).hexdigest(),
        },
    ]
    assert app_manifest["html_sha256"] == __import__("hashlib").sha256(html.encode("utf-8")).hexdigest()
    assert len(app_manifest["pages"]) == 2
    assert 'lang="pl"' in html
    assert "Northline Home" in html
    assert "O Northline Home" in html
    assert "Naprawy i konserwacja" in html
    assert "fikcyjna" in html.lower()


def test_demo_product_script_refuses_to_overwrite_existing_file_or_symlink(tmp_path):
    output = tmp_path / "already-there.zip"
    output.write_bytes(b"keep")
    import pytest
    with pytest.raises(FileExistsError):
        build_demo_product(output)
    assert output.read_bytes() == b"keep"


def test_demo_product_script_does_not_touch_predictable_neighbor_file(tmp_path):
    output = tmp_path / "dist" / "demo.zip"
    output.parent.mkdir()
    neighbor = output.with_name(output.name + ".tmp")
    neighbor.write_bytes(b"unrelated user data")

    build_demo_product(output)

    assert neighbor.read_bytes() == b"unrelated user data"
    assert output.is_file()


def test_demo_product_script_does_not_overwrite_file_created_during_generation(tmp_path, monkeypatch):
    import os
    import pytest

    output = tmp_path / "dist" / "demo.zip"
    output.parent.mkdir()
    original_link = os.link

    def racing_link(source, destination, *args, **kwargs):
        Path(destination).write_bytes(b"concurrent user file")
        return original_link(source, destination, *args, **kwargs)

    from pathlib import Path
    monkeypatch.setattr(os, "link", racing_link)
    with pytest.raises(FileExistsError):
        build_demo_product(output)
    assert output.read_bytes() == b"concurrent user file"
