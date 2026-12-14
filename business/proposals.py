from __future__ import annotations

import html
import os
import sqlite3
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from tools.path_security import resolve_workspace_path


class ProposalManager:
    """Creates local, reviewable proposal drafts for CRM leads; never sends them."""

    def __init__(self, database: str | Path = "data/astra.db", *, workspace: str | Path = "workspace") -> None:
        self.database = Path(database).expanduser().resolve()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS proposals(
                id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,title TEXT NOT NULL,scope TEXT NOT NULL,
                deliverables TEXT NOT NULL,price_minor INTEGER NOT NULL,currency TEXT NOT NULL,
                status TEXT NOT NULL,valid_until TEXT NOT NULL,artifact_path TEXT NOT NULL,
                created_at TEXT NOT NULL,FOREIGN KEY(lead_id) REFERENCES leads(id))""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_proposals_lead ON proposals(lead_id,created_at)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create(
        self,
        lead_id: str,
        *,
        title: str,
        scope: str,
        deliverables: str,
        price_minor: int,
        currency: str = "PLN",
        valid_days: int = 14,
    ) -> tuple[str, str]:
        if not all(isinstance(v, str) and v.strip() for v in (title, scope, deliverables)):
            raise ValueError("Tytuł, zakres i rezultaty oferty są wymagane.")
        if len(title) > 200 or len(scope) > 10_000 or len(deliverables) > 10_000:
            raise ValueError("Dane oferty przekraczają dozwolony rozmiar.")
        if isinstance(price_minor, bool) or not isinstance(price_minor, int) or not 0 <= price_minor <= 10**12:
            raise ValueError("Cena musi mieścić się w zakresie 0–10^12 najmniejszych jednostek waluty.")
        if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha():
            raise ValueError("Waluta musi być trzyznakowym kodem, np. PLN.")
        if isinstance(valid_days, bool) or not isinstance(valid_days, int) or not 1 <= valid_days <= 90:
            raise ValueError("Ważność oferty musi wynosić 1–90 dni.")
        currency = currency.upper()
        identifier = str(uuid.uuid4())
        created = datetime.now(timezone.utc)
        valid_until = (created + timedelta(days=valid_days)).date().isoformat()
        relative = f"proposals/{identifier}.md"
        target = resolve_workspace_path(self.workspace, relative)
        target.parent.mkdir(parents=True, exist_ok=True)

        with self._connection() as db:
            lead = db.execute("SELECT company,need FROM leads WHERE id=?", (lead_id,)).fetchone()
            if lead is None:
                raise KeyError(lead_id)
            amount = Decimal(price_minor) / Decimal(100)
            document = (
                f"# {html.escape(title.strip())}\n\n"
                f"**Klient:** {html.escape(lead['company'])}\n\n"
                f"**Potrzeba:** {html.escape(lead['need'])}\n\n"
                f"**Ważna do:** {valid_until}\n\n"
                f"**Cena:** {amount:.2f} {currency}\n\n"
                f"## Zakres\n\n{html.escape(scope.strip())}\n\n"
                f"## Rezultaty\n\n{html.escape(deliverables.strip())}\n\n"
                "## Warunki\n\n"
                "Harmonogram, sposób płatności i szczegółowe warunki wymagają uzgodnienia przed akceptacją.\n"
            )
            fd, temp_name = tempfile.mkstemp(prefix=f".{identifier}.", suffix=".tmp", dir=target.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                    stream.write(document)
                    stream.flush()
                    os.fsync(stream.fileno())
                db.execute(
                    """INSERT INTO proposals
                       (id,lead_id,title,scope,deliverables,price_minor,currency,status,valid_until,artifact_path,created_at)
                       VALUES (?,?,?,?,?,?,?,'draft',?,?,?)""",
                    (identifier, lead_id, title.strip(), scope.strip(), deliverables.strip(),
                     price_minor, currency, valid_until, relative, created.isoformat()),
                )
                os.replace(temp_name, target)
            except Exception:
                Path(temp_name).unlink(missing_ok=True)
                target.unlink(missing_ok=True)
                raise
        return identifier, relative

    def list(self, lead_id: str | None = None) -> list[dict[str, Any]]:
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM proposals" + (" WHERE lead_id=?" if lead_id else "") + " ORDER BY created_at DESC",
                ((lead_id,) if lead_id else ()),
            ).fetchall()
        return [dict(row) for row in rows]
