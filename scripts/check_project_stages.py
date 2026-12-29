from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TRACKER = ROOT / "docs" / "WORKSTREAMS_18.md"
ARCHIVE = ROOT / "docs" / "WORKSTREAMS_18_ARCHIVE_54.md"
_ALLOWED = {"NOT STARTED", "IN PROGRESS", "BLOCKED", "IMPLEMENTED", "TESTED", "COMPLETE"}
_STAGE = re.compile(r"^###\s+(\d{1,2})\.\s+(.+?)\s*$", re.MULTILINE)
_STATUS = re.compile(r"^\*\*Status:\s*(.*?)\*\*\s*$")
_COMPLETE_EVIDENCE = (
    ("Implementacja", re.compile(r"^\s*(?:-\s*)?Implementacja:\s*\S.+$", re.MULTILINE | re.IGNORECASE)),
    ("Integracja", re.compile(r"^\s*(?:-\s*)?Integracja:\s*\S.+$", re.MULTILINE | re.IGNORECASE)),
    ("Testy", re.compile(r"^\s*(?:-\s*)?Testy:\s*\S.+$", re.MULTILINE | re.IGNORECASE)),
    ("Bezpieczeństwo", re.compile(r"^\s*(?:-\s*)?Bezpieczeństwo:\s*\S.+$", re.MULTILINE | re.IGNORECASE)),
    ("Dokumentacja", re.compile(r"^\s*(?:-\s*)?Dokumentacja:\s*\S.+$", re.MULTILINE | re.IGNORECASE)),
    ("CI SHA", re.compile(r"^\s*(?:-\s*)?CI SHA:\s*[0-9a-f]{40}\s*$", re.MULTILINE | re.IGNORECASE)),
    ("Odbiór", re.compile(r"^\s*(?:-\s*)?Odbiór:\s*\S.+$", re.MULTILINE | re.IGNORECASE)),
)


def validate_stage_tracker(content: str, *, archive_exists: bool = True) -> list[str]:
    """Validate all 18 stages and require evidence before any stage is COMPLETE."""
    if not isinstance(content, str):
        return ["tracker content must be text"]

    errors: list[str] = []
    matches = list(_STAGE.finditer(content))
    numbers = [int(match.group(1)) for match in matches]
    if numbers != list(range(1, 19)):
        errors.append("tracker must contain stages numbered exactly 1 through 18 in order")

    lines = content.splitlines()
    for index, match in enumerate(matches):
        heading_line = content.count("\n", 0, match.start())
        status = None
        for line in lines[heading_line + 1 : heading_line + 4]:
            candidate = _STATUS.fullmatch(line.strip())
            if candidate:
                status = candidate.group(1)
                break
        if status not in _ALLOWED:
            errors.append(f"stage {match.group(1)} has a missing or invalid status")
            continue
        if status == "COMPLETE":
            end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
            section = content[match.start():end]
            missing = [label for label, pattern in _COMPLETE_EVIDENCE if not pattern.search(section)]
            if missing:
                errors.append(
                    f"stage {match.group(1)} cannot be COMPLETE without evidence fields: "
                    + ", ".join(missing)
                )

    if re.search(r"^\s*\d+\.\s+\[[ x~]\]", content, re.MULTILINE):
        errors.append("active tracker must not use the retired numbered substage checklist format")
    if not archive_exists:
        errors.append("legacy 54-substep archive is missing")
    return errors


def main() -> int:
    try:
        content = TRACKER.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"FAIL: cannot read {TRACKER}: {exc}", file=sys.stderr)
        return 1
    errors = validate_stage_tracker(content, archive_exists=ARCHIVE.is_file())
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("PASS: active tracker contains 18 full stages; legacy archive is present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
