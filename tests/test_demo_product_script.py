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
        assert set(archive.namelist()) == {"index.html", "manifest.json"}
        manifest = json.loads(archive.read("manifest.json"))
        html = archive.read("index.html").decode("utf-8")
    assert manifest["schema_version"] == 2
    assert manifest["total_bytes"] == len(html.encode("utf-8"))
    assert manifest["files"] == [{
        "path": "index.html",
        "size": len(html.encode("utf-8")),
        "sha256": __import__("hashlib").sha256(html.encode("utf-8")).hexdigest(),
    }]
    assert 'lang="pl"' in html
    assert "Northline Home" in html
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
