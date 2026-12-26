#!/usr/bin/env python3
"""Fail when the human-readable module catalog drifts from the code catalog."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.module_catalog import DEFAULT_MODULE_CATALOG

_HEADING = re.compile(
    r"^###\s+\d+\.\s+.+?—\s+`(?P<key>[a-z0-9_]+)`\s+—\s+(?P<status>[A-Z_]+)\s*$",
    re.MULTILINE,
)
_SUMMARY = {
    "total": re.compile(r"^- Moduły:\s*(\d+)\s*$", re.MULTILINE),
    "ready_local": re.compile(r"^- Lokalnie gotowe:\s*(\d+)\s*$", re.MULTILINE),
    "partial": re.compile(r"^- Częściowe:\s*(\d+)\s*$", re.MULTILINE),
    "disabled": re.compile(r"^- Wyłączone:\s*(\d+)\s*$", re.MULTILINE),
    "planned": re.compile(r"^- Planowane:\s*(\d+)\s*$", re.MULTILINE),
}
_STATUS = {
    "READY_LOCAL": "ready_local",
    "PARTIAL": "partial",
    "DISABLED": "disabled",
    "PLANNED": "planned",
}


def validate_document(document: str) -> list[str]:
    """Return actionable drift errors; an empty list means the document is current."""
    errors: list[str] = []
    code_modules = {item.key: item.status for item in DEFAULT_MODULE_CATALOG.list_modules()}
    headings = _HEADING.findall(document)
    doc_modules: dict[str, str] = {}
    for key, label in headings:
        if key in doc_modules:
            errors.append(f"duplicate module heading: {key}")
        status = _STATUS.get(label)
        if status is None:
            errors.append(f"unknown status label for {key}: {label}")
        else:
            doc_modules[key] = status

    missing = sorted(code_modules.keys() - doc_modules.keys())
    extra = sorted(doc_modules.keys() - code_modules.keys())
    if missing:
        errors.append(f"missing module headings: {', '.join(missing)}")
    if extra:
        errors.append(f"unknown module headings: {', '.join(extra)}")
    for key in sorted(code_modules.keys() & doc_modules.keys()):
        if code_modules[key] != doc_modules[key]:
            errors.append(f"status drift for {key}: code={code_modules[key]}, docs={doc_modules[key]}")

    expected = DEFAULT_MODULE_CATALOG.readiness_summary()
    for key, pattern in _SUMMARY.items():
        match = pattern.search(document)
        if match is None:
            errors.append(f"missing summary value: {key}")
        elif int(match.group(1)) != expected[key]:
            errors.append(f"summary drift for {key}: code={expected[key]}, docs={match.group(1)}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", type=Path, default=Path("docs/MODULE_CATALOG.md"))
    args = parser.parse_args(argv)
    try:
        document = args.path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Cannot read module catalog: {exc}", file=sys.stderr)
        return 2
    errors = validate_document(document)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Module catalog OK: {len(DEFAULT_MODULE_CATALOG.list_modules())} modules and summary match code.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
