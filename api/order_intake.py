from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from collections import defaultdict, deque
from contextlib import contextmanager
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from business.pricing import estimate_project


SERVICES = {
    "website": {"landing", "business", "portfolio", "store"},
    "app": {"dashboard", "booking", "client", "custom"},
    "automation": {"workflow", "integration", "reports", "custom"},
}
STYLES = {"modern", "elegant", "bold", "friendly"}
COMPLEXITIES = {"simple", "standard", "advanced"}
REQUIREMENT_FIELDS = {
    "website": {"pages", "features"},
    "app": {"users", "workflow"},
    "automation": {"current_tools", "trigger"},
}
EMAIL_RE = re.compile(r"^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,}$")
MAX_BODY_BYTES = 16 * 1024


class OrderValidationError(ValueError):
    pass


class OrderStore:
    """Small SQLite intake store. It deliberately exposes no public read endpoint."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS order_requests (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    service TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    style TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'new',
                    created_at TEXT NOT NULL,
                    lead_id TEXT,
                    complexity TEXT NOT NULL DEFAULT 'standard',
                    requirements TEXT NOT NULL DEFAULT '{}',
                    estimate_min_minor INTEGER NOT NULL DEFAULT 0,
                    estimate_max_minor INTEGER NOT NULL DEFAULT 0
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(order_requests)")}
            if "lead_id" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN lead_id TEXT")
            if "complexity" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN complexity TEXT NOT NULL DEFAULT 'standard'")
            if "requirements" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN requirements TEXT NOT NULL DEFAULT '{}'")
            if "estimate_min_minor" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN estimate_min_minor INTEGER NOT NULL DEFAULT 0")
            if "estimate_max_minor" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN estimate_max_minor INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE INDEX IF NOT EXISTS idx_order_requests_created ON order_requests(created_at)")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_order_requests_lead ON order_requests(lead_id) WHERE lead_id IS NOT NULL")
        if os.name == "posix":
            try:
                self.path.chmod(0o600)
            except OSError:
                pass

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=5000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def list_recent(self, limit: int = 100) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit musi należeć do zakresu 1–500.")
        with self._connection() as db:
            rows = db.execute(
                """SELECT id,name,service,detail,style,status,created_at,complexity,estimate_min_minor,estimate_max_minor
                   FROM order_requests ORDER BY created_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_by_id(self, order_id: str) -> dict[str, Any] | None:
        try:
            if str(uuid.UUID(order_id)) != order_id:
                return None
        except (ValueError, TypeError, AttributeError):
            return None
        with self._connection() as db:
            row = db.execute("SELECT * FROM order_requests WHERE id=?", (order_id,)).fetchone()
        return dict(row) if row is not None else None

    def link_lead(self, order_id: str, lead_id: str) -> bool:
        try:
            if str(uuid.UUID(order_id)) != order_id or str(uuid.UUID(lead_id)) != lead_id:
                return False
        except (ValueError, TypeError, AttributeError):
            return False
        with self._connection() as db:
            cursor = db.execute(
                "UPDATE order_requests SET lead_id=? WHERE id=? AND lead_id IS NULL",
                (lead_id, order_id),
            )
        return cursor.rowcount == 1

    def advance_status(self, order_id: str) -> str:
        transitions = {"new": "reviewed", "reviewed": "proposal", "proposal": "won"}
        with self._connection() as db:
            row = db.execute("SELECT status FROM order_requests WHERE id=?", (order_id,)).fetchone()
            if row is None:
                raise KeyError(order_id)
            next_status = transitions.get(row["status"])
            if next_status is None:
                raise ValueError("Zapytanie ma już status końcowy.")
            cursor = db.execute(
                "UPDATE order_requests SET status=? WHERE id=? AND status=?",
                (next_status, order_id, row["status"]),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Status zapytania zmienił się równolegle.")
        return next_status

    def mark_lost(self, order_id: str) -> bool:
        with self._connection() as db:
            cursor = db.execute(
                "UPDATE order_requests SET status='lost' WHERE id=? AND status IN ('new','reviewed','proposal')",
                (order_id,),
            )
        return cursor.rowcount == 1

    def create(self, payload: dict[str, Any]) -> str:
        identifier = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connection() as db:
            db.execute(
                """INSERT INTO order_requests
                   (id,name,email,service,detail,style,description,created_at,complexity,requirements,
                    estimate_min_minor,estimate_max_minor)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (identifier, payload["name"], payload["email"], payload["service"],
                 payload["detail"], payload["style"], payload["description"], created_at,
                 payload["complexity"], json.dumps(payload["requirements"], ensure_ascii=False),
                 estimate_project(payload["service"], payload["detail"], payload["complexity"]).min_minor,
                 estimate_project(payload["service"], payload["detail"], payload["complexity"]).max_minor),
            )
        return identifier


def validate_order(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise OrderValidationError("Treść zapytania musi być obiektem JSON.")

    def text_field(key: str, maximum: int, *, required: bool = True) -> str:
        value = data.get(key, "")
        if not isinstance(value, str):
            raise OrderValidationError(f"Pole {key} musi być tekstem.")
        value = value.strip()
        if required and not value:
            raise OrderValidationError(f"Pole {key} jest wymagane.")
        if len(value) > maximum:
            raise OrderValidationError(f"Pole {key} przekracza limit długości.")
        if any(ord(char) < 32 and char not in "\t\n\r" for char in value):
            raise OrderValidationError(f"Pole {key} zawiera niedozwolone znaki.")
        return value

    name = text_field("name", 100)
    email = text_field("email", 254).lower()
    service = text_field("service", 20)
    detail = text_field("detail", 30)
    style = text_field("style", 20)
    description = text_field("description", 1500, required=False)
    complexity = text_field("complexity", 20, required=False) or "standard"
    if complexity not in COMPLEXITIES:
        raise OrderValidationError("Nieprawidłowa złożoność projektu.")
    raw_requirements = data.get("requirements", {})
    if not isinstance(raw_requirements, dict):
        raise OrderValidationError("Wymagania projektu muszą być obiektem.")
    allowed_fields = REQUIREMENT_FIELDS.get(service, set())
    if set(raw_requirements) - allowed_fields:
        raise OrderValidationError("Wymagania zawierają pola niepasujące do wybranej usługi.")
    requirements: dict[str, str] = {}
    for key in sorted(allowed_fields):
        value = raw_requirements.get(key, "")
        if (not isinstance(value, str) or len(value) > 500
                or any(ord(char) < 32 and char not in "\t\n\r" for char in value)):
            raise OrderValidationError("Każde wymaganie musi być bezpiecznym tekstem do 500 znaków.")
        requirements[key] = value.strip()

    if not EMAIL_RE.fullmatch(email):
        raise OrderValidationError("Podaj poprawny adres e-mail.")
    if service not in SERVICES or detail not in SERVICES[service]:
        raise OrderValidationError("Nieprawidłowy rodzaj usługi.")
    if style not in STYLES:
        raise OrderValidationError("Nieprawidłowy styl projektu.")
    if data.get("consent") is not True:
        raise OrderValidationError("Wymagana jest zgoda na kontakt w sprawie zapytania.")

    return {
        "name": name, "email": email, "service": service,
        "detail": detail, "style": style, "description": description,
        "complexity": complexity, "requirements": requirements,
    }


class OrderIntakeApp:
    """Minimal WSGI API for same-origin order requests; no payments or file uploads."""

    def __init__(
        self,
        store: OrderStore,
        *,
        clock: Callable[[], float] = time.monotonic,
        limit: int = 5,
        window_seconds: int = 900,
    ) -> None:
        self.store = store
        self.clock = clock
        self.limit = limit
        self.window_seconds = window_seconds
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("Limit rate limiting musi należeć do zakresu 1–100.")
        if isinstance(window_seconds, bool) or not isinstance(window_seconds, int) or not 1 <= window_seconds <= 86400:
            raise ValueError("Okno rate limiting musi należeć do zakresu 1–86400 sekund.")
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._rate_lock = threading.Lock()

    def _response(self, start_response, status: str, payload: dict[str, Any]):
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
        ]
        start_response(status, headers)
        return [body]

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        if method == "GET" and path == "/api/health":
            return self._response(start_response, "200 OK", {"status": "ok"})
        if path != "/api/orders":
            return self._response(start_response, "404 Not Found", {"error": "Nie znaleziono endpointu."})
        if method != "POST":
            return self._response(start_response, "405 Method Not Allowed", {"error": "Dozwolona jest metoda POST."})

        origin = environ.get("HTTP_ORIGIN")
        if origin:
            parsed = urlsplit(origin)
            expected_host = environ.get("HTTP_HOST", "")
            expected_scheme = environ.get("wsgi.url_scheme", "http")
            if parsed.scheme != expected_scheme or parsed.netloc.lower() != expected_host.lower() or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
                return self._response(start_response, "403 Forbidden", {"error": "Żądanie z niedozwolonego źródła."})

        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            return self._response(start_response, "415 Unsupported Media Type", {"error": "Wymagany jest JSON."})
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            length = -1
        if length < 1 or length > MAX_BODY_BYTES:
            return self._response(start_response, "413 Payload Too Large", {"error": "Nieprawidłowy rozmiar zapytania."})

        client = environ.get("REMOTE_ADDR", "unknown")[:64]
        if client not in self._attempts and len(self._attempts) >= 4096:
            self._attempts.pop(next(iter(self._attempts)))
        now = self.clock()
        with self._rate_lock:
            attempts = self._attempts[client]
            while attempts and now - attempts[0] >= self.window_seconds:
                attempts.popleft()
            if len(attempts) >= self.limit:
                return self._response(start_response, "429 Too Many Requests", {"error": "Zbyt wiele prób. Spróbuj ponownie później."})
            attempts.append(now)

        try:
            raw = environ["wsgi.input"].read(length)
            if len(raw) != length:
                raise OrderValidationError("Niekompletne zapytanie.")
            data = json.loads(raw.decode("utf-8"))
            payload = validate_order(data)
            identifier = self.store.create(payload)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._response(start_response, "400 Bad Request", {"error": "Nieprawidłowy JSON."})
        except OrderValidationError as exc:
            return self._response(start_response, "400 Bad Request", {"error": str(exc)})
        except (OSError, sqlite3.Error):
            return self._response(start_response, "503 Service Unavailable", {"error": "Nie udało się zapisać zapytania. Spróbuj ponownie później."})

        estimate = estimate_project(payload["service"], payload["detail"], payload["complexity"])
        return self._response(start_response, "201 Created", {
            "id": identifier,
            "status": "received",
            "message": "Zapytanie zostało zapisane. Odpowiemy po sprawdzeniu zakresu.",
            "estimate": {"min_pln": estimate.min_pln, "max_pln": estimate.max_pln, "currency": "PLN"},
        })
