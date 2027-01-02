"""Strict in-memory ZIP v2 packaging and verification for Product Factory bundles."""
from __future__ import annotations

import io
import json
import stat
import unicodedata
import zipfile
from collections.abc import Mapping

from business.delivery_manifest import (
    MAX_FILE_BYTES,
    MAX_FILES,
    MAX_TOTAL_BYTES,
    build_delivery_manifest,
    verify_delivery_manifest,
)

MAX_ARCHIVE_BYTES = 10 * 1024 * 1024
MAX_MANIFEST_BYTES = 64 * 1024


def build_delivery_zip(files: Mapping[str, bytes]) -> bytes:
    """Create a deterministic, bounded ZIP v2 with an embedded integrity manifest."""
    manifest = build_delivery_manifest(files)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for entry in manifest["files"]:
            info = zipfile.ZipInfo(entry["path"], date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, files[entry["path"]])
        manifest_info = zipfile.ZipInfo("manifest.json", date_time=(2020, 1, 1, 0, 0, 0))
        manifest_info.compress_type = zipfile.ZIP_DEFLATED
        manifest_info.external_attr = (stat.S_IFREG | 0o600) << 16
        archive.writestr(
            manifest_info,
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        )
    result = output.getvalue()
    if len(result) > MAX_ARCHIVE_BYTES:
        raise ValueError("Paczka ZIP przekracza limit 10 MiB.")
    return result


def verify_delivery_zip(archive_bytes: bytes) -> dict[str, object]:
    """Verify a ZIP v2 fully in memory, without extracting any member to disk."""
    if not isinstance(archive_bytes, bytes):
        raise TypeError("Paczka ZIP musi być typu bytes.")
    if not archive_bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("Paczka ZIP jest pusta lub przekracza limit 10 MiB.")
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as archive:
            infos = archive.infolist()
            if not 2 <= len(infos) <= MAX_FILES + 1:
                raise ValueError("Paczka ZIP ma nieprawidłową liczbę wpisów.")
            names = [item.filename for item in infos]
            normalized_names = [unicodedata.normalize("NFC", name).casefold() for name in names]
            if len(names) != len(set(normalized_names)):
                raise ValueError("Paczka ZIP zawiera zduplikowane nazwy wpisów po normalizacji Unicode.")
            if names.count("manifest.json") != 1:
                raise ValueError("Paczka ZIP musi zawierać dokładnie jeden manifest.json.")
            total = 0
            for item in infos:
                if item.is_dir() or item.flag_bits & 0x1:
                    raise ValueError("Paczka ZIP zawiera katalog lub wpis szyfrowany.")
                if item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                    raise ValueError("Paczka ZIP używa nieobsługiwanej kompresji.")
                mode = (item.external_attr >> 16) & 0xFFFF
                kind = stat.S_IFMT(mode)
                if item.create_system == 3 and kind not in {0, stat.S_IFREG}:
                    raise ValueError("Paczka ZIP zawiera symlink lub plik specjalny.")
                if item.file_size <= 0 or item.file_size > (MAX_MANIFEST_BYTES if item.filename == "manifest.json" else MAX_FILE_BYTES):
                    raise ValueError("Wpis ZIP jest pusty lub przekracza limit rozmiaru.")
                if item.compress_size and item.file_size > max(1024 * 1024, item.compress_size * 100):
                    raise ValueError("Wpis ZIP przekracza limit współczynnika kompresji.")
                total += item.file_size
                if total > MAX_TOTAL_BYTES + MAX_MANIFEST_BYTES:
                    raise ValueError("Rozpakowana paczka ZIP przekracza limit łącznego rozmiaru.")
            manifest_raw = archive.read("manifest.json")
            manifest = json.loads(manifest_raw.decode("utf-8"))
            if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
                raise ValueError("Manifest ZIP ma nieprawidłowy format.")
            expected_names = {entry.get("path") for entry in manifest["files"] if isinstance(entry, dict)}
            if len(expected_names) != len(manifest["files"]) or set(names) != expected_names | {"manifest.json"}:
                raise ValueError("Zawartość ZIP nie odpowiada liście plików manifestu.")
            contents = {name: archive.read(name) for name in expected_names}
            verify_delivery_manifest(manifest, contents)
            if archive.testzip() is not None:
                raise ValueError("Paczka ZIP zawiera uszkodzony wpis.")
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError("Nie można bezpiecznie zweryfikować paczki ZIP.") from exc
    return {
        "passed": True,
        "schema_version": 2,
        "entries": sorted(expected_names),
        "file_count": len(expected_names),
        "total_bytes": manifest["total_bytes"],
    }
