from __future__ import annotations

import pytest

from business.delivery_manifest import (
    MAX_FILE_BYTES,
    MAX_FILES,
    MAX_TOTAL_BYTES,
    build_delivery_manifest,
    verify_delivery_manifest,
)


def test_manifest_is_deterministic_and_sorts_paths():
    first = build_delivery_manifest({"assets/site.css": b"body{}", "index.html": b"<html></html>"})
    second = build_delivery_manifest({"index.html": b"<html></html>", "assets/site.css": b"body{}"})
    assert first == second
    assert [item["path"] for item in first["files"]] == ["assets/site.css", "index.html"]
    assert first["schema_version"] == 2
    assert verify_delivery_manifest(first, {"index.html": b"<html></html>", "assets/site.css": b"body{}"})


@pytest.mark.parametrize("path", [
    "../escape.txt", "/absolute.txt", "C:/drive.txt", "assets\\site.css",
    "assets//site.css", "assets/./site.css", "assets/../site.css",
    "assets/trailing. ", "assets/bad\\x00name.css", "manifest.json", "MANIFEST.JSON",
])
def test_manifest_rejects_unsafe_paths(path):
    with pytest.raises(ValueError):
        build_delivery_manifest({path: b"x"})


@pytest.mark.parametrize("path", [
    "CON", "con.txt", "assets/PRN.css", "AUX.data", "nul.log",
    "COM1", "com9.txt", "LPT1.csv", "lpt9.bin",
    "COM¹.txt", "com²", "LPT³.log",
])
def test_manifest_rejects_windows_reserved_device_names(path):
    with pytest.raises(ValueError, match="zastrzeżoną nazwę urządzenia"):
        build_delivery_manifest({path: b"x"})


@pytest.mark.parametrize("path", ["console.txt", "com0.txt", "lpt10.txt", "assets/auxiliary.css"])
def test_manifest_allows_names_that_only_contain_reserved_name_fragments(path):
    assert build_delivery_manifest({path: b"x"})["files"][0]["path"] == path


def test_manifest_rejects_case_insensitive_duplicates():
    with pytest.raises(ValueError, match="wielkością liter"):
        build_delivery_manifest({"Index.html": b"a", "index.html": b"b"})


def test_manifest_rejects_non_bytes_empty_and_oversized_files():
    with pytest.raises(TypeError):
        build_delivery_manifest({"index.html": "text"})
    with pytest.raises(ValueError, match="pusty"):
        build_delivery_manifest({"index.html": b""})
    with pytest.raises(ValueError, match="2 MiB"):
        build_delivery_manifest({"index.html": b"x" * (MAX_FILE_BYTES + 1)})


def test_manifest_enforces_file_count_and_total_size_limits():
    with pytest.raises(ValueError, match="liczby plików"):
        build_delivery_manifest({f"{index}.txt": b"x" for index in range(MAX_FILES + 1)})
    payload = b"x" * MAX_FILE_BYTES
    with pytest.raises(ValueError, match="8 MiB"):
        build_delivery_manifest({f"{index}.bin": payload for index in range(MAX_TOTAL_BYTES // MAX_FILE_BYTES + 1)})


def test_manifest_verification_rejects_tampering_and_unknown_fields():
    files = {"index.html": b"<html></html>"}
    manifest = build_delivery_manifest(files)
    changed = {"index.html": b"<html>changed</html>"}
    with pytest.raises(ValueError, match="nie odpowiada"):
        verify_delivery_manifest(manifest, changed)
    with pytest.raises(ValueError, match="zestaw pól"):
        verify_delivery_manifest({**manifest, "extra": True}, files)
    with pytest.raises(ValueError, match="wersja"):
        verify_delivery_manifest({**manifest, "schema_version": 1}, files)


def test_manifest_rejects_non_mapping_and_empty_input():
    with pytest.raises(ValueError):
        build_delivery_manifest({})
    with pytest.raises(ValueError):
        build_delivery_manifest(None)


def test_manifest_rejects_unicode_normalization_collisions():
    import unicodedata

    composed = "café.txt"
    decomposed = unicodedata.normalize("NFD", composed)
    assert composed != decomposed
    with pytest.raises(ValueError, match="normalizacji Unicode"):
        build_delivery_manifest({composed: b"first", decomposed: b"second"})


def test_manifest_rejects_unpaired_unicode_surrogate_as_validation_error():
    with pytest.raises(ValueError, match="nieprawidłowe Unicode"):
        build_delivery_manifest({"invalid/\\ud800.txt": b"payload"})
