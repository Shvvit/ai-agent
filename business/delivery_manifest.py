"""Bounded, deterministic manifests for future multi-file Product Factory bundles.

This module deliberately accepts in-memory file bytes. It never opens paths, extracts
archives, follows symlinks, or performs network access.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping
from typing import Any

MAX_FILES = 128
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024
_WINDOWS_DEVICE_NAME = re.compile(r"^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])$", re.IGNORECASE)


def _validate_relative_path(path: object) -> str:
    if not isinstance(path, str) or not path or len(path) > 240:
        raise ValueError("Ścieżka pliku musi mieć 1–240 znaków.")
    if path.startswith("/") or "\\" in path or ":" in path:
        raise ValueError("Ścieżka pliku musi być względną ścieżką POSIX.")
    if any(ord(char) < 32 or ord(char) == 127 for char in path):
        raise ValueError("Ścieżka pliku zawiera znaki sterujące.")
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("Ścieżka pliku zawiera niedozwolony segment.")
    if any(part.endswith((".", " ")) for part in parts):
        raise ValueError("Ścieżka pliku ma niebezpieczną końcówkę segmentu.")
    # Windows reserves device names even when an extension is present (e.g. CON.txt).
    # Reject them on every platform so delivered ZIPs remain safely extractable cross-platform.
    if any(_WINDOWS_DEVICE_NAME.fullmatch(part.split(".", 1)[0].rstrip(" .")) for part in parts):
        raise ValueError("Ścieżka pliku zawiera zastrzeżoną nazwę urządzenia systemu Windows.")
    try:
        if any(len(part.encode("utf-8")) > 100 for part in parts):
            raise ValueError("Segment ścieżki jest zbyt długi.")
    except UnicodeEncodeError as exc:
        raise ValueError("Ścieżka zawiera nieprawidłowe Unicode.") from exc
    if path.casefold() == "manifest.json":
        raise ValueError("Nazwa manifest.json jest zarezerwowana.")
    return path


def build_delivery_manifest(files: Mapping[str, bytes]) -> dict[str, Any]:
    """Build a stable v2 manifest from bounded, already-read file contents."""
    if not isinstance(files, Mapping) or not files:
        raise ValueError("Manifest wymaga co najmniej jednego pliku.")
    if len(files) > MAX_FILES:
        raise ValueError("Manifest przekracza limit liczby plików.")
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    total = 0
    for raw_path, content in files.items():
        path = _validate_relative_path(raw_path)
        folded = unicodedata.normalize("NFC", path).casefold()
        if folded in seen:
            raise ValueError("Manifest zawiera ścieżki różniące się wielkością liter lub kolidujące po normalizacji Unicode.")
        seen.add(folded)
        if not isinstance(content, bytes):
            raise TypeError("Zawartość każdego pliku musi być typu bytes.")
        size = len(content)
        if size == 0 or size > MAX_FILE_BYTES:
            raise ValueError("Plik jest pusty lub przekracza limit 2 MiB.")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Łączny rozmiar plików przekracza limit 8 MiB.")
        entries.append({"path": path, "size": size, "sha256": hashlib.sha256(content).hexdigest()})
    entries.sort(key=lambda item: item["path"])
    return {"schema_version": 2, "files": entries, "total_bytes": total}


def verify_delivery_manifest(manifest: object, files: Mapping[str, bytes]) -> bool:
    """Verify exact membership, byte lengths and SHA-256 digests; reject extra keys."""
    if not isinstance(manifest, dict) or set(manifest) != {"schema_version", "files", "total_bytes"}:
        raise ValueError("Manifest ma nieprawidłowy zestaw pól.")
    if manifest["schema_version"] != 2 or isinstance(manifest["schema_version"], bool):
        raise ValueError("Nieobsługiwana wersja manifestu.")
    expected = build_delivery_manifest(files)
    if manifest != expected:
        raise ValueError("Manifest nie odpowiada zawartości plików.")
    return True
