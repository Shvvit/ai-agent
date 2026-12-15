from __future__ import annotations

import hashlib
import html
import json
import os
import sqlite3
import tempfile
import threading
import uuid
import zipfile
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
            product_columns = {row["name"] for row in db.execute("PRAGMA table_info(products)")}
            if "artifact_sha256" not in product_columns:
                db.execute("ALTER TABLE products ADD COLUMN artifact_sha256 TEXT")
            db.execute("""CREATE TABLE IF NOT EXISTS leads(
                id TEXT PRIMARY KEY,company TEXT NOT NULL,contact TEXT,need TEXT NOT NULL,
                status TEXT NOT NULL,estimated_value_minor INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'manual',source_url TEXT NOT NULL DEFAULT '')""")
            lead_columns = {row["name"] for row in db.execute("PRAGMA table_info(leads)")}
            if "source" not in lead_columns:
                db.execute("ALTER TABLE leads ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'")
            if "source_url" not in lead_columns:
                db.execute("ALTER TABLE leads ADD COLUMN source_url TEXT NOT NULL DEFAULT ''")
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
            db.execute("INSERT INTO products (id,title,description,status,artifact_path,qa_notes,updated_at) VALUES (?,?,?,'idea',NULL,'',?)",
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
        if (
            cta_url != cta_url.strip()
            or any(ord(character) < 33 or character.isspace() for character in cta_url)
            or "\\" in cta_url
            or len(cta_url) > 2048
        ):
            raise ValueError("Adres CTA zawiera niedozwolone znaki lub jest zbyt długi.")
        try:
            parsed = urlparse(cta_url)
            _ = parsed.port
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
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n", dir=target.parent,
                prefix=".index.", suffix=".tmp", delete=False,
            ) as stream:
                temporary_path = Path(stream.name)
                stream.write(document)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, target)
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise
        with self._lock, self._connection() as db:
            cursor = db.execute(
                "UPDATE products SET artifact_path=?,updated_at=? WHERE id=? AND status='building'",
                (relative, datetime.now(timezone.utc).isoformat(), product_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Stan produktu zmienił się podczas generowania; artefakt nie został przypisany.")
        return relative

    def advance_product(self, product_id: str, *, artifact_path: str | None = None,
                        qa_notes: str | None = None, approved_delivery: bool = False) -> str:
        if not isinstance(approved_delivery, bool):
            raise TypeError("approved_delivery musi być wartością bool.")
        if artifact_path is not None and not isinstance(artifact_path, str):
            raise TypeError("Ścieżka artefaktu musi być tekstem.")
        if qa_notes is not None and not isinstance(qa_notes, str):
            raise TypeError("Notatki QA muszą być tekstem.")
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if row is None:
                raise KeyError(product_id)
            current = row["status"]
            if current == "ready" and not approved_delivery:
                raise PermissionError("Dostarczenie wymaga osobnej, jawnej zgody.")
            if approved_delivery and current != "ready":
                raise ValueError("Zgoda na dostarczenie może być użyta wyłącznie dla produktu ready.")
            if current not in _PRODUCT_STATES:
                raise ValueError("Produkt jest już dostarczony.")
            next_state = _PRODUCT_STATES[current]
            selected_path = artifact_path or row["artifact_path"]
            selected_notes = qa_notes if qa_notes is not None else row["qa_notes"]
            artifact_digest = row["artifact_sha256"]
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
                artifact_digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
                selected_notes = (selected_notes or "") + "\nAutomated QA: " + ", ".join(report["passed_checks"])
            elif next_state == "delivered":
                if not selected_path:
                    raise ValueError("Produkt nie ma wskazanego artefaktu.")
                resolved = resolve_workspace_path(self.workspace, selected_path)
                if not resolved.is_file():
                    raise FileNotFoundError("Artefakt produktu nie istnieje w workspace.")
                from business.quality import inspect_static_html
                report = inspect_static_html(resolved)
                if not report["passed"]:
                    raise ValueError("Produkt nie przechodzi ponownej kontroli przed dostarczeniem.")
                current_digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
                if artifact_digest and current_digest != artifact_digest:
                    raise ValueError("Artefakt zmienił się po zatwierdzeniu QA; nie można go dostarczyć.")
                artifact_digest = current_digest
            db.execute(
                "UPDATE products SET status=?,artifact_path=?,qa_notes=?,artifact_sha256=?,updated_at=? WHERE id=?",
                (next_state, selected_path, selected_notes, artifact_digest,
                 datetime.now(timezone.utc).isoformat(), product_id),
            )
            return next_state

    def create_delivery_package(self, product_id: str) -> str:
        """Create a bounded, reproducible handover ZIP for a QA-approved product."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)
        if row["status"] not in {"ready", "delivered"}:
            raise PermissionError("Paczka może powstać wyłącznie dla produktu po zatwierdzeniu QA.")
        relative = row["artifact_path"]
        if not relative:
            raise ValueError("Produkt nie ma artefaktu do spakowania.")
        artifact = resolve_workspace_path(self.workspace, relative)
        if not artifact.is_file():
            raise FileNotFoundError("Artefakt produktu nie istnieje.")
        if artifact.stat().st_size <= 0 or artifact.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("Artefakt przekracza dozwolony rozmiar paczki (2 MiB).")
        source = artifact.read_bytes()
        digest = hashlib.sha256(source).hexdigest()
        if not row["artifact_sha256"] or digest != row["artifact_sha256"]:
            raise ValueError("Artefakt zmienił się po QA; paczka nie zostanie utworzona.")
        from business.quality import inspect_static_html
        report = inspect_static_html(artifact)
        if not report["passed"]:
            raise ValueError("Artefakt nie przechodzi ponownej kontroli QA.")
        if hashlib.sha256(artifact.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Artefakt zmienił się podczas przygotowywania paczki.")
        manifest = {
            "schema_version": 1,
            "product_id": product_id,
            "title": row["title"],
            "description": row["description"],
            "artifact": "index.html",
            "artifact_sha256": digest,
            "artifact_bytes": len(source),
            "qa_passed": True,
            "qa_checks": report["passed_checks"],
        }
        handover = (
            f"# {row['title']}\n\n"
            f"{row['description']}\n\n"
            "## Zawartość paczki\n\n"
            "- `index.html` — gotowa statyczna strona.\n"
            "- `manifest.json` — metadane produktu i suma SHA-256 artefaktu.\n\n"
            "## Kontrola jakości\n\n"
            "Automatyczna kontrola statycznego HTML zakończona pomyślnie. "
            "Przed publikacją sprawdź stronę w docelowej przeglądarce i środowisku hostingu.\n\n"
            "## Publikacja\n\n"
            "Ta paczka nie została opublikowana ani wdrożona. Skonfiguruj hosting, "
            "domenę, formularze i analitykę zgodnie z uzgodnionym zakresem klienta.\n"
        )
        package_relative = f"products/{product_id}/delivery-package.zip"
        package = resolve_workspace_path(self.workspace, package_relative)
        package.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=package.parent, prefix=".delivery-", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                archive.writestr("index.html", source)
                archive.writestr("HANDOVER.md", handover)
                archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
            if temporary.stat().st_size > 4 * 1024 * 1024:
                raise ValueError("Wygenerowana paczka przekracza limit 4 MiB.")
            with temporary.open("r+b") as stream:
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, package)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return package_relative
    def add_lead(self, company: str, need: str, contact: str | None = None,
                 estimated_value_minor: int = 0, *, source: str = "manual",
                 source_url: str = "") -> str:
        if not isinstance(company, str) or not isinstance(need, str):
            raise TypeError("Firma i potrzeba leada muszą być tekstem.")
        if contact is not None and not isinstance(contact, str):
            raise TypeError("Kontakt leada musi być tekstem lub None.")
        if not company.strip() or not need.strip():
            raise ValueError("Firma i potrzeba leada są wymagane.")
        if len(company) > 200 or len(need) > 10_000 or (contact is not None and len(contact) > 500):
            raise ValueError("Dane leada przekraczają dozwolony rozmiar.")
        if not isinstance(source, str) or not source.strip() or len(source) > 80:
            raise ValueError("Źródło leada musi być tekstem o długości 1–80 znaków.")
        if not isinstance(source_url, str) or len(source_url) > 2048:
            raise ValueError("Adres źródła jest nieprawidłowy.")
        if source_url:
            parsed_source = urlparse(source_url)
            if (parsed_source.scheme != "https" or not parsed_source.hostname
                    or parsed_source.username is not None or parsed_source.password is not None
                    or any(char.isspace() for char in source_url)):
                raise ValueError("Adres źródła musi być poprawnym adresem HTTPS.")
        if isinstance(estimated_value_minor, bool) or not isinstance(estimated_value_minor, int):
            raise TypeError("Szacowana wartość musi być liczbą całkowitą w najmniejszych jednostkach waluty.")
        if not 0 <= estimated_value_minor <= 10**12:
            raise ValueError("Szacowana wartość musi mieścić się w zakresie 0–10^12.")
        identifier = str(uuid.uuid4())
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO leads
                   (id,company,contact,need,status,estimated_value_minor,notes,updated_at,source,source_url)
                   VALUES (?,?,?,?,'new',?,'',?,?,?)""",
                (identifier, company.strip(), contact, need.strip(), estimated_value_minor,
                 datetime.now(timezone.utc).isoformat(), source.strip(), source_url.strip()),
            )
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
