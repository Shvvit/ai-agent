from __future__ import annotations

import html
import os
import re
import sqlite3
import stat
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
        if not isinstance(lead_id, str) or not lead_id or len(lead_id) > 128 or any(ord(char) < 32 or ord(char) == 127 for char in lead_id):
            raise ValueError("Nieprawidłowy identyfikator leada.")
        if not all(isinstance(v, str) and v.strip() for v in (title, scope, deliverables)):
            raise ValueError("Tytuł, zakres i rezultaty oferty są wymagane.")
        if len(title) > 200 or len(scope) > 10_000 or len(deliverables) > 10_000:
            raise ValueError("Dane oferty przekraczają dozwolony rozmiar.")
        for value in (title, scope, deliverables):
            if any((ord(char) < 32 and char not in "\\n\\r\\t") or ord(char) == 127 for char in value):
                raise ValueError("Dane oferty zawierają niedozwolone znaki sterujące.")
        if isinstance(price_minor, bool) or not isinstance(price_minor, int) or not 0 <= price_minor <= 10**12:
            raise ValueError("Cena musi mieścić się w zakresie 0–10^12 najmniejszych jednostek waluty.")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency):
            raise ValueError("Waluta musi być trzyznakowym kodem ASCII, np. PLN.")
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

    def get(self, proposal_id: str) -> dict[str, Any]:
        """Return one proposal by its canonical identifier."""
        try:
            if not isinstance(proposal_id, str) or str(uuid.UUID(proposal_id)) != proposal_id:
                raise ValueError("Nieprawidłowy identyfikator oferty.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator oferty.") from exc
        with self._connection() as db:
            row = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        if row is None:
            raise KeyError(proposal_id)
        return dict(row)

    def read_artifact(self, proposal_id: str) -> str:
        """Read a bounded regular proposal artifact without following symlinks."""
        record = self.get(proposal_id)
        expected = f"proposals/{proposal_id}.md"
        if record.get("artifact_path") != expected:
            raise ValueError("Nieprawidłowa ścieżka artefaktu oferty.")
        target = resolve_workspace_path(self.workspace, expected)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            descriptor = os.open(target, flags)
            with os.fdopen(descriptor, "rb") as stream:
                metadata = os.fstat(stream.fileno())
                if not stat.S_ISREG(metadata.st_mode):
                    raise ValueError("Artefakt oferty nie jest zwykłym plikiem.")
                if metadata.st_size <= 0 or metadata.st_size > 128 * 1024:
                    raise ValueError("Rozmiar artefaktu oferty jest poza dozwolonym zakresem.")
                raw = stream.read(128 * 1024 + 1)
                if len(raw) != metadata.st_size or len(raw) > 128 * 1024:
                    raise ValueError("Artefakt oferty zmienił się podczas odczytu.")
            return raw.decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ValueError("Nie można bezpiecznie odczytać artefaktu oferty.") from exc

    def update_status(
        self, proposal_id: str, status: str, *, expected_status: str = "draft"
    ) -> dict[str, Any]:
        """Apply one explicit draft decision; stale writes and terminal-state changes fail."""
        try:
            if not isinstance(proposal_id, str) or str(uuid.UUID(proposal_id)) != proposal_id:
                raise ValueError("Nieprawidłowy identyfikator oferty.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator oferty.") from exc
        if not isinstance(status, str) or status not in {"approved", "rejected"}:
            raise ValueError("Dozwolone decyzje to approved albo rejected.")
        if not isinstance(expected_status, str) or expected_status != "draft":
            raise ValueError("Oczekiwany status musi wynosić draft.")
        with self._connection() as db:
            cursor = db.execute(
                "UPDATE proposals SET status=? WHERE id=? AND status=?",
                (status, proposal_id, expected_status),
            )
            if cursor.rowcount != 1:
                exists = db.execute("SELECT 1 FROM proposals WHERE id=?", (proposal_id,)).fetchone()
                if exists is None:
                    raise KeyError(proposal_id)
                raise ValueError("Oferta została już rozstrzygnięta lub zmieniła status.")
            row = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
            event_type = "proposal.approved" if status == "approved" else "proposal.rejected"
            summary = "Lokalnie zatwierdzono szkic oferty." if status == "approved" else "Lokalnie odrzucono szkic oferty."
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), row["lead_id"], event_type, summary, datetime.now(timezone.utc).isoformat()),
            )
        return dict(row)

    def list(
        self, lead_id: str | None = None, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        """Return a bounded newest-first page without loading the entire proposal table."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("Limit ofert musi należeć do zakresu 1–200.")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 1_000_000:
            raise ValueError("Przesunięcie ofert musi należeć do zakresu 0–1000000.")
        if lead_id is not None and (not isinstance(lead_id, str) or not lead_id or len(lead_id) > 128):
            raise ValueError("Nieprawidłowy identyfikator leada.")
        query = "SELECT * FROM proposals"
        values: tuple[Any, ...] = ()
        if lead_id is not None:
            query += " WHERE lead_id=?"
            values = (lead_id,)
        query += " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
        values += (limit, offset)
        with self._connection() as db:
            rows = db.execute(query, values).fetchall()
        return [dict(row) for row in rows]
