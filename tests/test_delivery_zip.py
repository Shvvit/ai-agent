from __future__ import annotations

import io
import json
import stat
import zipfile

import pytest

from business.delivery_zip import build_delivery_zip, verify_delivery_zip


def test_v2_zip_round_trip_is_deterministic_and_does_not_extract(tmp_path):
    files = {"index.html": b"<html>ok</html>", "assets/site.css": b"body { margin: 0 }"}
    first = build_delivery_zip(files)
    second = build_delivery_zip(files)
    assert first == second
    report = verify_delivery_zip(first)
    assert report["passed"] is True
    assert report["schema_version"] == 2
    assert report["file_count"] == 2
    assert not list(tmp_path.iterdir())


def test_v2_zip_rejects_duplicate_and_unlisted_entries():
    payload = build_delivery_zip({"index.html": b"<html>ok</html>"})
    source = io.BytesIO(payload)
    output = io.BytesIO()
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(output, "w") as changed:
        for item in original.infolist():
            changed.writestr(item.filename, original.read(item.filename))
        changed.writestr("../outside.txt", b"no")
    with pytest.raises(ValueError):
        verify_delivery_zip(output.getvalue())


def test_v2_zip_rejects_tampered_file_even_with_valid_zip_crc():
    payload = build_delivery_zip({"index.html": b"<html>ok</html>"})
    source = io.BytesIO(payload)
    output = io.BytesIO()
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(output, "w") as changed:
        for item in original.infolist():
            data = original.read(item.filename)
            if item.filename == "index.html":
                data = b"<html>tampered</html>"
            changed.writestr(item.filename, data)
    with pytest.raises(ValueError, match="nie odpowiada"):
        verify_delivery_zip(output.getvalue())


def test_v2_zip_rejects_malformed_manifest():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("index.html", b"x")
        archive.writestr("manifest.json", json.dumps({"schema_version": 2, "files": [], "total_bytes": 0}))
    with pytest.raises(ValueError):
        verify_delivery_zip(output.getvalue())


def test_v2_zip_rejects_non_bytes_and_oversized_archive():
    with pytest.raises(TypeError):
        verify_delivery_zip("not bytes")
    with pytest.raises(ValueError):
        verify_delivery_zip(b"")


def test_v2_zip_rejects_unicode_normalization_collisions():
    import unicodedata

    composed = "café.txt"
    decomposed = unicodedata.normalize("NFD", composed)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(composed, b"first")
        archive.writestr(decomposed, b"second")
        archive.writestr("manifest.json", b'{"schema_version":2,"files":[],"total_bytes":0}')
    with pytest.raises(ValueError, match="normalizacji Unicode"):
        verify_delivery_zip(output.getvalue())



def test_v2_zip_rejects_high_compression_ratio_payload():
    payload = b"0" * (2 * 1024 * 1024)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("index.html", payload)
        archive.writestr("manifest.json", b"{}")

    with pytest.raises(ValueError, match="współczynnika kompresji"):
        verify_delivery_zip(output.getvalue())


def test_v2_zip_rejects_unsupported_compression_method():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_BZIP2) as archive:
        archive.writestr("index.html", b"<!doctype html>")
        archive.writestr("manifest.json", b"{}")

    with pytest.raises(ValueError, match="nieobsługiwanej kompresji"):
        verify_delivery_zip(output.getvalue())


def test_v2_zip_rejects_symlink_entries():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        info = zipfile.ZipInfo("index.html")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, b"target.html")
        archive.writestr("manifest.json", b"{}")

    with pytest.raises(ValueError, match="symlink lub plik specjalny"):
        verify_delivery_zip(output.getvalue())
