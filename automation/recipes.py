from __future__ import annotations

import csv
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from tools.path_security import resolve_workspace_path


MAX_CSV_BYTES = 10 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 100
MAX_GROUPS = 5_000
MAX_SUM_COLUMNS = 20


class CsvReportAutomation:
    """Deterministic local CSV summary recipe; no model, shell or network access."""

    def __init__(self, workspace: str | Path = "workspace") -> None:
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_markdown(value: str) -> str:
        cleaned = "".join(char for char in value if ord(char) >= 32 or char == "\\t")
        return (cleaned.replace("\\", "\\\\").replace("`", "\\`")
                .replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
                .replace("\r", " ").replace("\n", " "))

    def run(self, payload: dict[str, Any]) -> str:
        if not isinstance(payload, dict):
            raise ValueError("Payload raportu CSV musi być obiektem.")
        source_path = payload.get("source_path")
        output_path = payload.get("output_path")
        group_by = payload.get("group_by", "")
        sum_columns = payload.get("sum_columns", [])
        if not isinstance(source_path, str) or not source_path.strip() or len(source_path) > 300:
            raise ValueError("Nieprawidłowa ścieżka pliku CSV.")
        if not isinstance(output_path, str) or not output_path.strip() or len(output_path) > 300:
            raise ValueError("Nieprawidłowa ścieżka raportu.")
        if not isinstance(group_by, str) or len(group_by) > 120:
            raise ValueError("Nieprawidłowa kolumna grupowania.")
        if (not isinstance(sum_columns, list) or len(sum_columns) > MAX_SUM_COLUMNS
                or any(not isinstance(item, str) or len(item) > 120 for item in sum_columns)
                or len(set(sum_columns)) != len(sum_columns)):
            raise ValueError("Nieprawidłowa lista kolumn sumowania.")
        source = resolve_workspace_path(self.workspace, source_path)
        target = resolve_workspace_path(self.workspace, output_path)
        if source == target:
            raise ValueError("Plik źródłowy i raport muszą mieć różne ścieżki.")
        if not source.is_file():
            raise FileNotFoundError("Nie znaleziono pliku CSV w workspace.")
        if source.stat().st_size <= 0 or source.stat().st_size > MAX_CSV_BYTES:
            raise ValueError("Plik CSV musi mieć rozmiar od 1 bajta do 10 MiB.")

        counts: Counter[str] = Counter()
        sums = {column: Decimal(0) for column in sum_columns}
        row_count = 0
        with source.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames
            if not headers or len(headers) > MAX_COLUMNS or any(not h or not h.strip() for h in headers):
                raise ValueError("CSV musi mieć od 1 do 100 nazwanych kolumn.")
            if len(set(headers)) != len(headers):
                raise ValueError("Nagłówki CSV muszą być unikalne.")
            if group_by and group_by not in headers:
                raise ValueError("Kolumna grupowania nie istnieje w CSV.")
            if any(column not in headers for column in sum_columns):
                raise ValueError("Kolumna sumowania nie istnieje w CSV.")
            for row in reader:
                row_count += 1
                if row_count > MAX_ROWS:
                    raise ValueError("CSV przekracza limit 100 000 wierszy.")
                if None in row:
                    raise ValueError("Wiersz CSV ma więcej pól niż nagłówek.")
                if group_by:
                    key = (row.get(group_by) or "").strip() or "(puste)"
                    counts[key] += 1
                    if len(counts) > MAX_GROUPS:
                        raise ValueError("Raport przekracza limit 5 000 grup.")
                for column in sum_columns:
                    raw_value = (row.get(column) or "").strip()
                    if not raw_value:
                        continue
                    try:
                        if len(raw_value) > 64:
                        raise ValueError(f"Kolumna {column} zawiera zbyt długą wartość liczbową.")
                    try:
                        value = Decimal(raw_value)
                    except InvalidOperation as exc:
                        raise ValueError(f"Kolumna {column} zawiera nienumeryczną wartość.") from exc
                    if (not value.is_finite() or len(value.as_tuple().digits) > 18
                            or abs(value.adjusted()) > 12):
                        raise ValueError(f"Kolumna {column} zawiera niedozwoloną wartość liczbową.")
                    sums[column] += value

        lines = [
            "# Raport CSV",
            "",
            f"- Plik źródłowy: `{self._safe_markdown(source_path)}`",
            f"- Wygenerowano: {datetime.now(timezone.utc).isoformat()}",
            f"- Liczba wierszy: {row_count}",
            f"- Liczba kolumn: {len(headers)}",
        ]
        if sums:
            lines.extend(["", "## Sumy kolumn"])
            for column, value in sums.items():
                lines.append(f"- `{self._safe_markdown(column)}`: {format(value, 'f')}")
        if group_by:
            lines.extend(["", f"## Grupowanie: {self._safe_markdown(group_by)}"])
            for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:100]:
                lines.append(f"- {self._safe_markdown(key)}: {count}")
        lines.append("")
        document = "\n".join(lines)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n",
                dir=target.parent, prefix=".csv-report-", suffix=".tmp", delete=False,
            ) as output:
                temporary = Path(output.name)
                output.write(document)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, target)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return str(target.relative_to(self.workspace))
