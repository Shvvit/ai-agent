from __future__ import annotations

import os
import sqlite3
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.path_security import resolve_workspace_path


class OutreachManager:
    """Creates review-only outreach drafts. This module has no sending capability."""

    def __init__(self, database: str | Path = "data/astra.db", *,
                 workspace: str | Path = "workspace") -> None:
        requested_path = Path(database).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy outreach nie może być dowiązaniem symbolicznym.")
        self.database = requested_path.resolve()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS outreach_drafts(
                id TEXT PRIMARY KEY, lead_id TEXT NOT NULL, channel TEXT NOT NULL,
                subject TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
                artifact_path TEXT NOT NULL, created_at TEXT NOT NULL,
                FOREIGN KEY(lead_id) REFERENCES leads(id))""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_outreach_lead ON outreach_drafts(lead_id,created_at)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout=10000")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_draft(self, lead_id: str, offer: str, *, channel: str = "email") -> tuple[str, str]:
        if not isinstance(lead_id, str) or len(lead_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator leada.")
        try:
            if str(uuid.UUID(lead_id)) != lead_id:
                raise ValueError("Nieprawidłowy identyfikator leada.")
        except (ValueError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator leada.") from exc
        if not isinstance(channel, str) or channel not in {"email", "social"}:
            raise ValueError("Dozwolone kanały: email lub social.")
        if not isinstance(offer, str) or not offer.strip() or len(offer) > 2000:
            raise ValueError("Opis propozycji musi mieć 1–2000 znaków.")
        with self._connection() as db:
            lead = db.execute(
                "SELECT company,contact,need FROM leads WHERE id=?", (lead_id,)
            ).fetchone()
            if lead is None:
                raise KeyError(lead_id)
            identifier = str(uuid.uuid4())
            subject = f"Propozycja współpracy dla {lead['company']}"[:180]
            greeting = "Dzień dobry,"
            body = (
                f"{greeting}\n\n"
                f"Kontaktuję się w sprawie możliwego wsparcia dla firmy {lead['company']}.\n"
                f"Zauważona potrzeba / kontekst: {lead['need'][:1200]}\n\n"
                f"Proponowany zakres: {offer.strip()}\n\n"
                "Jeśli temat jest aktualny, mogę przygotować krótki zakres prac i orientacyjną wycenę. "
                "Jeśli to nieodpowiedni kontakt, proszę dać znać — nie będę ponawiać wiadomości.\n\n"
                "Pozdrawiam,\n[Twoje imię]\n\n"
                "[SZKIC — sprawdź prawidłowość danych, podstawę kontaktu i treść przed wysłaniem.]\n"
            )
            if channel == "social":
                subject = "Wiadomość prywatna"
                body = (
                    f"Dzień dobry! Kontaktuję się w sprawie możliwego wsparcia dla {lead['company']}. "
                    f"{offer.strip()} Jeśli to nie jest temat dla Państwa, proszę zignorować wiadomość. "
                    "Pozdrawiam!\n\n[SZKIC — wymaga ręcznej weryfikacji przed użyciem.]"
                )
            relative = f"outreach/{identifier}.md"
            target = resolve_workspace_path(self.workspace, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            content = f"# {subject}\n\nKanał: {channel}\nStatus: draft — nie wysłano\n\n{body}"
            temporary: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", newline="\n",
                    dir=target.parent, prefix=".draft-", suffix=".tmp", delete=False,
                ) as stream:
                    temporary = Path(stream.name)
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
                db.execute(
                    """INSERT INTO outreach_drafts
                       (id,lead_id,channel,subject,body,status,artifact_path,created_at)
                       VALUES (?,?,?,?,?,'draft',?,?)""",
                    (identifier, lead_id, channel, subject, body, relative,
                     datetime.now(timezone.utc).isoformat()),
                )
            except Exception:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
                target.unlink(missing_ok=True)
                raise
        return relative, body

    def list_drafts(self, lead_id: str | None = None) -> list[dict[str, Any]]:
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM outreach_drafts" + (" WHERE lead_id=?" if lead_id else "") + " ORDER BY created_at DESC",
                ((lead_id,) if lead_id else ()),
            ).fetchall()
        return [dict(row) for row in rows]
