from __future__ import annotations

import html
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from tools.path_security import resolve_workspace_path


_PRODUCT_STATES = {"idea": "scoped", "scoped": "building", "building": "qa", "qa": "ready", "ready": "delivered"}
_LEAD_STATES = {"new", "qualified", "proposal", "won", "lost"}


class BusinessPipeline:
    """Local product workflow and CRM tracker; never contacts leads or publishes work."""

    def __init__(self, path: str | Path = "data/astra.db", *, workspace: str | Path = "workspace") -> None:
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS products(
                id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,
                status TEXT NOT NULL,artifact_path TEXT,qa_notes TEXT,updated_at TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS leads(
                id TEXT PRIMARY KEY,company TEXT NOT NULL,contact TEXT,need TEXT NOT NULL,
                status TEXT NOT NULL,estimated_value_minor INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_products_status ON products(status)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_product(self, title: str, description: str) -> str:
        if not isinstance(title, str) or not isinstance(description, str):
            raise TypeError("Tytuł i opis produktu muszą być tekstem.")
        if not title.strip() or not description.strip():
            raise ValueError("Tytuł i opis produktu są wymagane.")
        if len(title) > 200 or len(description) > 10_000:
            raise ValueError("Dane produktu przekraczają dozwolony rozmiar.")
        identifier = str(uuid.uuid4())
        with self._lock, self._connection() as db:
            db.execute("INSERT INTO products VALUES (?,?,?,'idea',NULL,'',?)",
                       (identifier, title.strip(), description.strip(), datetime.now(timezone.utc).isoformat()))
        return identifier

    def list_products(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM products" + (" WHERE status=?" if status else "") + " ORDER BY updated_at DESC",
                              ((status,) if status else ())).fetchall()
        return [dict(row) for row in rows]

    def build_static_site(self, product_id: str, *, headline: str, body: str,
                          cta_label: str = "Contact", cta_url: str = "#contact") -> str:
        if not all(isinstance(value, str) and value.strip() for value in (headline, body, cta_label, cta_url)):
            raise ValueError("Treść strony i CTA nie mogą być puste.")
        if any(ord(character) < 32 for character in cta_url) or len(cta_url) > 2048:
            raise ValueError("Adres CTA zawiera niedozwolone znaki lub jest zbyt długi.")
        try:
            parsed = urlparse(cta_url)
            safe_https = (
                parsed.scheme == "https"
                and bool(parsed.hostname)
                and parsed.username is None
                and parsed.password is None
            )
            safe_anchor = parsed.scheme == "" and not parsed.netloc and cta_url.startswith("#")
        except ValueError as exc:
            raise ValueError("Nieprawidłowy adres CTA.") from exc
        if not (safe_https or safe_anchor):
            raise ValueError("CTA może wskazywać wyłącznie poprawny adres HTTPS lub kotwicę strony.")
        if len(headline) > 200 or len(body) > 10_000 or len(cta_label) > 80:
            raise ValueError("Treść strony przekracza dozwolony rozmiar.")
        with self._lock, self._connection() as db:
            row = db.execute("SELECT status FROM products WHERE id=?", (product_id,)).fetchone()
            if row is None:
                raise KeyError(product_id)
            if row["status"] != "building":
                raise ValueError("Produkt musi być w stanie building przed generowaniem.")
        relative = f"products/{product_id}/index.html"
        target = resolve_workspace_path(self.workspace, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        document = f"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(headline)}</title><meta name="description" content="{html.escape(body[:250], quote=True)}">
<style>body{{font:16px/1.6 system-ui,sans-serif;max-width:760px;margin:12vh auto;padding:24px;color:#18212b}}h1{{font-size:clamp(2rem,6vw,4rem)}}a{{display:inline-block;padding:12px 20px;background:#18212b;color:white;text-decoration:none;border-radius:8px}}</style>
</head><body><main><h1>{html.escape(headline)}</h1><p>{html.escape(body)}</p><a href="{html.escape(cta_url, quote=True)}">{html.escape(cta_label)}</a></main></body></html>"""
        target.write_text(document, encoding="utf-8")
        with self._lock, self._connection() as db:
            db.execute("UPDATE products SET artifact_path=?,updated_at=? WHERE id=? AND status='building'",
                       (relative, datetime.now(timezone.utc).isoformat(), product_id))
        return relative

    def advance_product(self, product_id: str, *, artifact_path: str | None = None,
                        qa_notes: str | None = None, approved_delivery: bool = False) -> str:
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if row is None:
                raise KeyError(product_id)
            current = row["status"]
            if current == "ready" and not approved_delivery:
                raise PermissionError("Dostarczenie wymaga osobnej, jawnej zgody.")
            if current not in _PRODUCT_STATES:
                raise ValueError("Produkt jest już dostarczony.")
            next_state = _PRODUCT_STATES[current]
            selected_path = artifact_path or row["artifact_path"]
            selected_notes = qa_notes or row["qa_notes"]
            if next_state in {"qa", "ready"} and not selected_notes:
                raise ValueError("Przejście do QA/ready wymaga udokumentowanej kontroli jakości.")
            if next_state == "ready":
                if not selected_path:
                    raise ValueError("Produkt nie ma wskazanego artefaktu.")
                resolved = resolve_workspace_path(self.workspace, selected_path)
                if not resolved.is_file():
                    raise FileNotFoundError("Artefakt produktu nie istnieje w workspace.")
                from business.quality import inspect_static_html
                report = inspect_static_html(resolved)
                if not report["passed"]:
                    failures = "; ".join(report["failures"])
                    raise ValueError(f"Automatyczna kontrola jakości nie przeszła: {failures}")
                selected_notes = (selected_notes or "") + "\\nAutomated QA: " + ", ".join(report["passed_checks"])
            db.execute("UPDATE products SET status=?,artifact_path=?,qa_notes=?,updated_at=? WHERE id=?",
                       (next_state, selected_path, selected_notes, datetime.now(timezone.utc).isoformat(), product_id))
            return next_state

    def add_lead(self, company: str, need: str, contact: str | None = None,
                 estimated_value_minor: int = 0) -> str:
        if not isinstance(company, str) or not isinstance(need, str):
            raise TypeError("Firma i potrzeba leada muszą być tekstem.")
        if contact is not None and not isinstance(contact, str):
            raise TypeError("Kontakt leada musi być tekstem lub None.")
        if not company.strip() or not need.strip():
            raise ValueError("Firma i potrzeba leada są wymagane.")
        if len(company) > 200 or len(need) > 10_000 or (contact is not None and len(contact) > 500):
            raise ValueError("Dane leada przekraczają dozwolony rozmiar.")
        if isinstance(estimated_value_minor, bool) or not isinstance(estimated_value_minor, int):
            raise TypeError("Szacowana wartość musi być liczbą całkowitą w najmniejszych jednostkach waluty.")
        if not 0 <= estimated_value_minor <= 10**12:
            raise ValueError("Szacowana wartość musi mieścić się w zakresie 0–10^12.")
        identifier = str(uuid.uuid4())
        with self._lock, self._connection() as db:
            db.execute("INSERT INTO leads VALUES (?,?,?,?,'new',?,'',?)",
                       (identifier, company.strip(), contact, need.strip(), estimated_value_minor,
                        datetime.now(timezone.utc).isoformat()))
        return identifier

    def update_lead(self, lead_id: str, status: str, notes: str = "") -> None:
        if status not in _LEAD_STATES:
            raise ValueError("Nieznany status leada.")
        if not isinstance(notes, str):
            raise TypeError("Notatki leada muszą być tekstem.")
        with self._lock, self._connection() as db:
            cur = db.execute("UPDATE leads SET status=?,notes=?,updated_at=? WHERE id=?",
                             (status, notes[:4000], datetime.now(timezone.utc).isoformat(), lead_id))
            if cur.rowcount != 1:
                raise KeyError(lead_id)

    def list_leads(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM leads" + (" WHERE status=?" if status else "") + " ORDER BY updated_at DESC",
                              ((status,) if status else ())).fetchall()
        return [dict(row) for row in rows]
