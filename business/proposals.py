from __future__ import annotations

import hashlib
import html
import json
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
        requested_path = Path(database).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy ofert nie może być dowiązaniem symbolicznym.")
        self.database = requested_path.resolve()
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
            db.execute("""CREATE TABLE IF NOT EXISTS proposal_decisions(
                id TEXT PRIMARY KEY,proposal_id TEXT NOT NULL UNIQUE,lead_id TEXT NOT NULL,
                decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
                snapshot_sha256 TEXT NOT NULL,scope_sha256 TEXT NOT NULL,
                actor TEXT NOT NULL,created_at TEXT NOT NULL,
                FOREIGN KEY(proposal_id) REFERENCES proposals(id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS proposal_revisions(
                id TEXT PRIMARY KEY,previous_proposal_id TEXT NOT NULL,new_proposal_id TEXT NOT NULL UNIQUE,
                change_summary TEXT NOT NULL,previous_snapshot_sha256 TEXT NOT NULL,created_at TEXT NOT NULL,
                FOREIGN KEY(previous_proposal_id) REFERENCES proposals(id),
                FOREIGN KEY(new_proposal_id) REFERENCES proposals(id))""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_proposal_revisions_previous ON proposal_revisions(previous_proposal_id,created_at)")
            db.execute("""CREATE TRIGGER IF NOT EXISTS proposal_decisions_no_update
                BEFORE UPDATE ON proposal_decisions BEGIN
                SELECT RAISE(ABORT, 'proposal decisions are append-only');
            END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS proposal_decisions_no_delete
                BEFORE DELETE ON proposal_decisions BEGIN
                SELECT RAISE(ABORT, 'proposal decisions are append-only');
            END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS proposal_revisions_no_update
                BEFORE UPDATE ON proposal_revisions BEGIN
                SELECT RAISE(ABORT, 'proposal revisions are append-only');
            END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS proposal_revisions_no_delete
                BEFORE DELETE ON proposal_revisions BEGIN
                SELECT RAISE(ABORT, 'proposal revisions are append-only');
            END""")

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
        supersedes_id: str | None = None,
        change_summary: str | None = None,
    ) -> tuple[str, str]:
        if not isinstance(lead_id, str) or not lead_id or len(lead_id) > 128 or any(ord(char) < 32 or ord(char) == 127 for char in lead_id):
            raise ValueError("Nieprawidłowy identyfikator leada.")
        if not all(isinstance(v, str) and v.strip() for v in (title, scope, deliverables)):
            raise ValueError("Tytuł, zakres i rezultaty oferty są wymagane.")
        if len(title) > 200 or len(scope) > 10_000 or len(deliverables) > 10_000:
            raise ValueError("Dane oferty przekraczają dozwolony rozmiar.")
        for value in (title, scope, deliverables):
            if any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in value):
                raise ValueError("Dane oferty zawierają niedozwolone znaki sterujące.")
        if isinstance(price_minor, bool) or not isinstance(price_minor, int) or not 0 <= price_minor <= 10**12:
            raise ValueError("Cena musi mieścić się w zakresie 0–10^12 najmniejszych jednostek waluty.")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency):
            raise ValueError("Waluta musi być trzyznakowym kodem ASCII, np. PLN.")
        if isinstance(valid_days, bool) or not isinstance(valid_days, int) or not 1 <= valid_days <= 90:
            raise ValueError("Ważność oferty musi wynosić 1–90 dni.")
        currency = currency.upper()
        if supersedes_id is None:
            if change_summary is not None:
                raise ValueError("Opis zmiany wymaga wskazania poprzedniej zatwierdzonej oferty.")
        else:
            try:
                if not isinstance(supersedes_id, str) or str(uuid.UUID(supersedes_id)) != supersedes_id:
                    raise ValueError("Nieprawidłowy identyfikator poprzedniej oferty.")
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValueError("Nieprawidłowy identyfikator poprzedniej oferty.") from exc
            if not isinstance(change_summary, str) or not change_summary.strip() or len(change_summary) > 2000:
                raise ValueError("Opis zmiany musi zawierać 1–2000 znaków.")
            if any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in change_summary):
                raise ValueError("Opis zmiany zawiera niedozwolone znaki sterujące.")
            try:
                change_summary.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise ValueError("Opis zmiany zawiera nieprawidłowe Unicode.") from exc
            change_summary = change_summary.strip()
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
            previous_decision = None
            if supersedes_id is not None:
                previous = db.execute("SELECT * FROM proposals WHERE id=?", (supersedes_id,)).fetchone()
                previous_decision = db.execute(
                    "SELECT * FROM proposal_decisions WHERE proposal_id=?", (supersedes_id,)
                ).fetchone()
                if previous is None:
                    raise KeyError(supersedes_id)
                if previous["lead_id"] != lead_id or previous["status"] != "approved":
                    raise ValueError("Zmiana zakresu wymaga wcześniejszej zatwierdzonej oferty tego samego leada.")
                if (
                    previous_decision is None
                    or previous_decision["decision"] != "approved"
                    or previous_decision["lead_id"] != previous["lead_id"]
                    or previous_decision["snapshot_sha256"] != self._snapshot_sha256(previous)
                    or previous_decision["scope_sha256"] != self._scope_sha256(previous)
                ):
                    raise ValueError("Nie można utworzyć rewizji: akceptacja poprzedniego zakresu jest nieobecna lub niezgodna.")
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
                if supersedes_id is not None and previous_decision is not None:
                    db.execute(
                        """INSERT INTO proposal_revisions
                           (id,previous_proposal_id,new_proposal_id,change_summary,previous_snapshot_sha256,created_at)
                           VALUES (?,?,?,?,?,?)""",
                        (str(uuid.uuid4()), supersedes_id, identifier, change_summary,
                         previous_decision["snapshot_sha256"], created.isoformat()),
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

    @staticmethod
    def _snapshot_sha256(row: Any) -> str:
        fields = ("id", "lead_id", "title", "scope", "deliverables", "price_minor", "currency", "valid_until")
        snapshot = {field: row[field] for field in fields}
        encoded = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _scope_sha256(row: Any) -> str:
        snapshot = {"scope": row["scope"], "deliverables": row["deliverables"]}
        encoded = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def create_revision(
        self,
        proposal_id: str,
        *,
        change_summary: str,
        title: str,
        scope: str,
        deliverables: str,
        price_minor: int,
        currency: str = "PLN",
        valid_days: int = 14,
    ) -> tuple[str, str]:
        """Create a new draft linked to a verified, approved proposal; never mutate accepted scope."""
        previous = self.get(proposal_id)
        return self.create(
            previous["lead_id"], title=title, scope=scope, deliverables=deliverables,
            price_minor=price_minor, currency=currency, valid_days=valid_days,
            supersedes_id=proposal_id, change_summary=change_summary,
        )

    def get_decision(self, proposal_id: str) -> dict[str, Any]:
        try:
            if not isinstance(proposal_id, str) or str(uuid.UUID(proposal_id)) != proposal_id:
                raise ValueError("Nieprawidłowy identyfikator oferty.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator oferty.") from exc
        with self._connection() as db:
            row = db.execute("SELECT * FROM proposal_decisions WHERE proposal_id=?", (proposal_id,)).fetchone()
        if row is None:
            raise KeyError(proposal_id)
        return dict(row)

    def verify_decision(self, proposal_id: str) -> bool:
        """Verify that the recorded decision still matches the current proposal snapshot."""
        try:
            if not isinstance(proposal_id, str) or str(uuid.UUID(proposal_id)) != proposal_id:
                raise ValueError("Nieprawidłowy identyfikator oferty.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator oferty.") from exc
        with self._connection() as db:
            proposal = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
            decision = db.execute("SELECT * FROM proposal_decisions WHERE proposal_id=?", (proposal_id,)).fetchone()
        if proposal is None:
            raise KeyError(proposal_id)
        if decision is None:
            return False
        return (
            decision["decision"] == proposal["status"]
            and decision["lead_id"] == proposal["lead_id"]
            and decision["snapshot_sha256"] == self._snapshot_sha256(proposal)
            and decision["scope_sha256"] == self._scope_sha256(proposal)
        )

    def list_revisions(self, proposal_id: str, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        try:
            if not isinstance(proposal_id, str) or str(uuid.UUID(proposal_id)) != proposal_id:
                raise ValueError("Nieprawidłowy identyfikator oferty.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator oferty.") from exc
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("Limit rewizji musi należeć do zakresu 1–200.")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 1_000_000:
            raise ValueError("Przesunięcie rewizji musi należeć do zakresu 0–1000000.")
        with self._connection() as db:
            exists = db.execute("SELECT 1 FROM proposals WHERE id=?", (proposal_id,)).fetchone()
            if exists is None:
                raise KeyError(proposal_id)
            rows = db.execute(
                """SELECT * FROM proposal_revisions
                   WHERE previous_proposal_id=? OR new_proposal_id=?
                   ORDER BY created_at,id LIMIT ? OFFSET ?""",
                (proposal_id, proposal_id, limit, offset),
            ).fetchall()
        return [dict(row) for row in rows]

    def update_status(
        self, proposal_id: str, status: str, *, expected_status: str = "draft",
        confirmation: str | None = None, actor: str = "local-owner",
    ) -> dict[str, Any]:
        """Record a terminal decision and snapshot hashes in one SQLite transaction."""
        try:
            if not isinstance(proposal_id, str) or str(uuid.UUID(proposal_id)) != proposal_id:
                raise ValueError("Nieprawidłowy identyfikator oferty.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator oferty.") from exc
        if not isinstance(status, str) or status not in {"approved", "rejected"}:
            raise ValueError("Dozwolone decyzje to approved albo rejected.")
        if not isinstance(expected_status, str) or expected_status != "draft":
            raise ValueError("Oczekiwany status musi wynosić draft.")
        required_confirmation = "APPROVE" if status == "approved" else "REJECT"
        if confirmation != required_confirmation:
            raise ValueError(f"Wymagane jest dokładne potwierdzenie {required_confirmation}.")
        if (
            not isinstance(actor, str) or not actor.strip() or len(actor) > 120
            or any(ord(char) < 32 or ord(char) == 127 for char in actor)
        ):
            raise ValueError("Nieprawidłowy identyfikator osoby zapisującej decyzję.")
        actor = actor.strip()
        try:
            actor.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("Identyfikator osoby zawiera nieprawidłowe Unicode.") from exc
        with self._connection() as db:
            row = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
            if row is None:
                raise KeyError(proposal_id)
            if row["status"] != expected_status:
                raise ValueError("Oferta została już rozstrzygnięta lub zmieniła status.")
            snapshot_hash = self._snapshot_sha256(row)
            scope_hash = self._scope_sha256(row)
            created_at = datetime.now(timezone.utc).isoformat()
            cursor = db.execute(
                "UPDATE proposals SET status=? WHERE id=? AND status=?",
                (status, proposal_id, expected_status),
            )
            if cursor.rowcount != 1:
                raise ValueError("Oferta została już rozstrzygnięta lub zmieniła status.")
            db.execute(
                """INSERT INTO proposal_decisions
                   (id,proposal_id,lead_id,decision,snapshot_sha256,scope_sha256,actor,created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()), proposal_id, row["lead_id"], status,
                 snapshot_hash, scope_hash, actor, created_at),
            )
            event_type = "proposal.approved" if status == "approved" else "proposal.rejected"
            summary = "Lokalnie zatwierdzono szkic oferty." if status == "approved" else "Lokalnie odrzucono szkic oferty."
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), row["lead_id"], event_type, summary, created_at),
            )
            updated = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        return dict(updated)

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
