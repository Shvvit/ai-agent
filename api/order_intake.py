from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import struct
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from business.pricing import estimate_project
from security.rate_limiter import SlidingWindowRateLimiter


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
MAX_REFERENCE_BYTES = 5 * 1024 * 1024
REFERENCE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
_PNG_SIGNATURE = bytes.fromhex("89504e470d0a1a0a")
_PNG_END = bytes.fromhex("0000000049454e44ae426082")
_JPEG_START = bytes.fromhex("ffd8ff")
_JPEG_END = bytes.fromhex("ffd9")
MAX_REFERENCE_PIXELS = 20_000_000
_JPEG_SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _dimensions_allowed(dimensions: tuple[int, int] | None) -> bool:
    if dimensions is None:
        return False
    width, height = dimensions
    return 1 <= width <= 10000 and 1 <= height <= 10000 and width * height <= MAX_REFERENCE_PIXELS


def _jpeg_dimensions(raw: bytes) -> tuple[int, int] | None:
    if not raw.startswith(_JPEG_START) or not raw.endswith(_JPEG_END):
        return None
    index = 2
    while index < len(raw) - 2:
        if raw[index] != 0xFF:
            return None
        while index < len(raw) and raw[index] == 0xFF:
            index += 1
        if index >= len(raw):
            return None
        marker = raw[index]
        index += 1
        if marker in {0xD8, 0xD9, 0x01, *range(0xD0, 0xD8)}:
            continue
        if index + 2 > len(raw):
            return None
        segment_length = int.from_bytes(raw[index:index + 2], "big")
        if segment_length < 2 or index + segment_length > len(raw):
            return None
        if marker in _JPEG_SOF_MARKERS:
            if segment_length < 8:
                return None
            height = int.from_bytes(raw[index + 3:index + 5], "big")
            width = int.from_bytes(raw[index + 5:index + 7], "big")
            components = raw[index + 7]
            if segment_length < 8 + 3 * components:
                return None
            return width, height
        if marker == 0xDA:
            return None
        index += segment_length
    return None


def _webp_dimensions(raw: bytes) -> tuple[int, int] | None:
    if len(raw) < 20 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        return None
    if int.from_bytes(raw[4:8], "little") + 8 != len(raw):
        return None
    index = 12
    while index + 8 <= len(raw):
        chunk_type = raw[index:index + 4]
        chunk_size = int.from_bytes(raw[index + 4:index + 8], "little")
        data_start = index + 8
        data_end = data_start + chunk_size
        if data_end > len(raw):
            return None
        if chunk_type == b"VP8X":
            if chunk_size < 10:
                return None
            width = int.from_bytes(raw[data_start + 4:data_start + 7], "little") + 1
            height = int.from_bytes(raw[data_start + 7:data_start + 10], "little") + 1
            return width, height
        if chunk_type == b"VP8 ":
            if chunk_size < 10 or raw[data_start + 3:data_start + 6] != bytes.fromhex("9d012a"):
                return None
            width = int.from_bytes(raw[data_start + 6:data_start + 8], "little") & 0x3FFF
            height = int.from_bytes(raw[data_start + 8:data_start + 10], "little") & 0x3FFF
            return width, height
        if chunk_type == b"VP8L":
            if chunk_size < 5 or raw[data_start] != 0x2F:
                return None
            bits = int.from_bytes(raw[data_start + 1:data_start + 5], "little")
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
            return width, height
        index = data_end + (chunk_size & 1)
    return None


class OrderValidationError(ValueError):
    pass


class OrderStore:
    """Small SQLite intake store. It deliberately exposes no public read endpoint."""

    def __init__(self, path: str | Path) -> None:
        requested_path = Path(path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy intake nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        requested_upload_dir = self.path.parent / "order_uploads"
        if requested_upload_dir.is_symlink():
            raise ValueError("Katalog plików referencyjnych nie może być dowiązaniem symbolicznym.")
        requested_upload_dir.mkdir(parents=True, exist_ok=True)
        if requested_upload_dir.is_symlink() or not requested_upload_dir.is_dir():
            raise ValueError("Katalog plików referencyjnych musi być zwykłym katalogiem.")
        self.upload_dir = requested_upload_dir.resolve(strict=True)
        if not self.upload_dir.is_relative_to(self.path.parent):
            raise ValueError("Katalog plików referencyjnych musi pozostać w katalogu danych.")
        if os.name == "posix":
            try:
                self.upload_dir.chmod(0o700)
            except OSError:
                pass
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
                    estimate_max_minor INTEGER NOT NULL DEFAULT 0,
                    attachment_path TEXT,
                    attachment_mime TEXT,
                    attachment_sha256 TEXT,
                    attachment_bytes INTEGER NOT NULL DEFAULT 0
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
            if "attachment_path" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN attachment_path TEXT")
            if "attachment_mime" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN attachment_mime TEXT")
            if "attachment_sha256" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN attachment_sha256 TEXT")
            if "attachment_bytes" not in columns:
                db.execute("ALTER TABLE order_requests ADD COLUMN attachment_bytes INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE INDEX IF NOT EXISTS idx_order_requests_created ON order_requests(created_at)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_order_requests_created_id ON order_requests(created_at,id)")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_order_requests_lead ON order_requests(lead_id) WHERE lead_id IS NOT NULL")
        if os.name == "posix":
            try:
                self.path.chmod(0o600)
            except OSError:
                pass

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout=5000")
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
                """SELECT id,name,service,detail,style,status,created_at,complexity,estimate_min_minor,estimate_max_minor,
                          attachment_mime,attachment_bytes
                   FROM order_requests ORDER BY created_at DESC,id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_after(self, created_at: str | None, order_id: str | None, *, limit: int = 500) -> list[dict[str, Any]]:
        """Return orders after a durable composite cursor, oldest first."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit musi należeć do zakresu 1–500.")
        if (created_at is None) != (order_id is None):
            raise ValueError("Kursor zamówień musi zawierać oba pola albo żadne.")
        if created_at is not None and (
            not isinstance(created_at, str) or not created_at or
            not isinstance(order_id, str) or not order_id
        ):
            raise ValueError("Nieprawidłowy kursor zamówień.")
        with self._connection() as db:
            if created_at is None:
                rows = db.execute(
                    """SELECT id,name,service,detail,style,status,created_at,complexity,estimate_min_minor,estimate_max_minor,
                              attachment_mime,attachment_bytes
                       FROM order_requests ORDER BY created_at ASC,id ASC LIMIT ?""",
                    (limit,),
                ).fetchall()
            else:
                rows = db.execute(
                    """SELECT id,name,service,detail,style,status,created_at,complexity,estimate_min_minor,estimate_max_minor,
                              attachment_mime,attachment_bytes
                       FROM order_requests
                       WHERE created_at > ? OR (created_at = ? AND id > ?)
                       ORDER BY created_at ASC,id ASC LIMIT ?""",
                    (created_at, created_at, order_id, limit),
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

    def attach_reference(self, order_id: str, raw: bytes, mime: str) -> dict[str, Any]:
        try:
            if str(uuid.UUID(order_id)) != order_id:
                raise ValueError("invalid id")
        except (ValueError, TypeError, AttributeError) as exc:
            raise OrderValidationError("Nieprawidłowy identyfikator zapytania.") from exc
        if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_REFERENCE_BYTES:
            raise OrderValidationError("Plik musi mieć rozmiar od 1 bajta do 5 MiB.")
        if mime not in REFERENCE_TYPES:
            raise OrderValidationError("Dozwolone są wyłącznie pliki PNG, JPEG i WebP.")
        detected = None
        if raw.startswith(_PNG_SIGNATURE) and len(raw) >= 45 and raw[12:16] == b"IHDR":
            width, height = struct.unpack(">II", raw[16:24])
            if _dimensions_allowed((width, height)) and raw.endswith(_PNG_END):
                detected = "image/png"
        elif _dimensions_allowed(_jpeg_dimensions(raw)):
            detected = "image/jpeg"
        elif _dimensions_allowed(_webp_dimensions(raw)):
            detected = "image/webp"
        if detected != mime:
            raise OrderValidationError("Zawartość pliku nie odpowiada zadeklarowanemu formatowi obrazu.")

        attachment_id = str(uuid.uuid4())
        relative = f"order_uploads/{attachment_id}.{REFERENCE_TYPES[mime]}"
        target = (self.path.parent / relative).resolve()
        if not target.is_relative_to(self.upload_dir):
            raise OrderValidationError("Nieprawidłowa ścieżka pliku.")
        temporary: Path | None = None
        digest = hashlib.sha256(raw).hexdigest()
        try:
            with tempfile.NamedTemporaryFile(dir=self.upload_dir, prefix=".upload-", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            if os.name == "posix":
                target.chmod(0o600)
            with self._connection() as db:
                cursor = db.execute(
                    """UPDATE order_requests SET attachment_path=?,attachment_mime=?,
                       attachment_sha256=?,attachment_bytes=?
                       WHERE id=? AND attachment_path IS NULL""",
                    (relative, mime, digest, len(raw), order_id),
                )
                if cursor.rowcount != 1:
                    exists = db.execute(
                        "SELECT 1 FROM order_requests WHERE id=?", (order_id,)
                    ).fetchone()
                    if exists is None:
                        raise KeyError(order_id)
                    raise OrderValidationError("Do tego zapytania dodano już plik referencyjny.")
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise
        return {"mime": mime, "bytes": len(raw), "sha256": digest}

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
        estimate = estimate_project(payload["service"], payload["detail"], payload["complexity"])
        with self._connection() as db:
            db.execute(
                """INSERT INTO order_requests
                   (id,name,email,service,detail,style,description,created_at,complexity,requirements,
                    estimate_min_minor,estimate_max_minor)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (identifier, payload["name"], payload["email"], payload["service"],
                 payload["detail"], payload["style"], payload["description"], created_at,
                 payload["complexity"], json.dumps(payload["requirements"], ensure_ascii=False),
                 estimate.min_minor, estimate.max_minor),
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
    """Same-origin order intake with private local image storage; no payment processing."""

    def __init__(
        self,
        store: OrderStore,
        *,
        clock: Callable[[], float] = time.monotonic,
        limit: int = 5,
        window_seconds: int = 900,
    ) -> None:
        self.store = store
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("Limit rate limiting musi należeć do zakresu 1–100.")
        if isinstance(window_seconds, bool) or not isinstance(window_seconds, int) or not 1 <= window_seconds <= 86400:
            raise ValueError("Okno rate limiting musi należeć do zakresu 1–86400 sekund.")
        # Hard-cap client buckets and reject new keys at capacity. Never evict
        # active clients, which would let an attacker reset another client's quota.
        self._rate_limiter = SlidingWindowRateLimiter(
            limit=limit, window_seconds=window_seconds, max_keys=4096, clock=clock,
        )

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

    def _origin_allowed(self, environ) -> bool:
        origin = environ.get("HTTP_ORIGIN")
        if not origin:
            return True
        try:
            parsed = urlsplit(origin)
            expected_host = environ.get("HTTP_HOST", "")
            expected_scheme = environ.get("wsgi.url_scheme", "http")
            return (
                parsed.scheme == expected_scheme
                and parsed.netloc.lower() == expected_host.lower()
                and parsed.path in ("", "/")
                and not parsed.query
                and not parsed.fragment
            )
        except ValueError:
            return False

    def _check_rate_limit(self, environ, scope: str = "orders") -> bool:
        raw_address = environ.get("REMOTE_ADDR", "unknown")
        address = raw_address if isinstance(raw_address, str) else "unknown"
        client = f"{address[:64]}:{scope}"
        try:
            return self._rate_limiter.allow(client).allowed
        except (RuntimeError, ValueError):
            # A broken clock or malformed server-side client key must fail closed.
            return False

    def _upload_reference(self, environ, start_response, order_id: str):
        if environ.get("REQUEST_METHOD", "GET").upper() != "POST":
            return self._response(start_response, "405 Method Not Allowed", {"error": "Dozwolona jest metoda POST."})
        if not self._origin_allowed(environ):
            return self._response(start_response, "403 Forbidden", {"error": "Żądanie z niedozwolonego źródła."})
        mime = environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower()
        if mime not in REFERENCE_TYPES:
            return self._response(start_response, "415 Unsupported Media Type", {"error": "Dozwolone są pliki PNG, JPEG i WebP."})
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            length = -1
        if length < 1 or length > MAX_REFERENCE_BYTES:
            return self._response(start_response, "413 Payload Too Large", {"error": "Plik przekracza limit 5 MiB lub jest pusty."})
        if not self._check_rate_limit(environ, "reference"):
            return self._response(start_response, "429 Too Many Requests", {"error": "Zbyt wiele prób. Spróbuj ponownie później."})
        try:
            raw = environ["wsgi.input"].read(length)
            if len(raw) != length:
                raise OrderValidationError("Niekompletny plik.")
            metadata = self.store.attach_reference(order_id, raw, mime)
        except KeyError:
            return self._response(start_response, "404 Not Found", {"error": "Nie znaleziono zapytania."})
        except OrderValidationError as exc:
            return self._response(start_response, "400 Bad Request", {"error": str(exc)})
        except (OSError, sqlite3.Error):
            return self._response(start_response, "503 Service Unavailable", {"error": "Nie udało się bezpiecznie zapisać pliku."})
        return self._response(start_response, "201 Created", {"status": "stored", "attachment": metadata})

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        if method == "GET" and path == "/api/health":
            return self._response(start_response, "200 OK", {"status": "ok"})
        reference_match = re.fullmatch(r"/api/orders/([0-9a-f-]{36})/reference", path)
        if reference_match:
            return self._upload_reference(environ, start_response, reference_match.group(1))
        if path != "/api/orders":
            return self._response(start_response, "404 Not Found", {"error": "Nie znaleziono endpointu."})
        if method != "POST":
            return self._response(start_response, "405 Method Not Allowed", {"error": "Dozwolona jest metoda POST."})

        if not self._origin_allowed(environ):
            return self._response(start_response, "403 Forbidden", {"error": "Żądanie z niedozwolonego źródła."})

        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            return self._response(start_response, "415 Unsupported Media Type", {"error": "Wymagany jest JSON."})
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            length = -1
        if length < 1 or length > MAX_BODY_BYTES:
            return self._response(start_response, "413 Payload Too Large", {"error": "Nieprawidłowy rozmiar zapytania."})

        if not self._check_rate_limit(environ):
            return self._response(start_response, "429 Too Many Requests", {"error": "Zbyt wiele prób. Spróbuj ponownie później."})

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
