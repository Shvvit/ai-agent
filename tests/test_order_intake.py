from __future__ import annotations

from contextlib import closing

import io
import os
import json

import pytest

from api.order_intake import OrderIntakeApp, OrderStore, validate_order


@pytest.fixture
def app(tmp_path):
    return OrderIntakeApp(OrderStore(tmp_path / "orders.db"))


def request(app, payload=None, *, method="POST", path="/api/orders", origin=None, content_type="application/json", raw=None, remote="127.0.0.1"):
    body = raw if raw is not None else json.dumps(payload or {}).encode()
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "CONTENT_TYPE": content_type,
        "CONTENT_LENGTH": str(len(body)),
        "REMOTE_ADDR": remote,
        "HTTP_HOST": "localhost:8765",
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(body),
    }
    if origin is not None:
        environ["HTTP_ORIGIN"] = origin
    captured = {}
    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)
    result = b"".join(app(environ, start_response))
    return captured, json.loads(result)


def valid_payload(**overrides):
    data = {
        "name": "Jan Kowalski",
        "email": "JAN@example.com",
        "service": "website",
        "detail": "landing",
        "style": "modern",
        "description": "Strona dla małej firmy",
        "complexity": "standard",
        "requirements": {"pages": "Start, Oferta", "features": "Formularz"},
        "consent": True,
    }
    data.update(overrides)
    return data


def test_valid_order_is_persisted_and_returns_reference(app, tmp_path):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    assert body["status"] == "received"
    assert body["estimate"] == {"min_pln": 200, "max_pln": 400, "currency": "PLN"}
    import sqlite3
    with closing(sqlite3.connect(tmp_path / "orders.db")) as db, db:
        row = db.execute("SELECT name,email,service,detail,style,status,estimate_min_minor,estimate_max_minor FROM order_requests").fetchone()
    assert row == ("Jan Kowalski", "jan@example.com", "website", "landing", "modern", "new", 20000, 40000)
    recent = app.store.list_recent()
    assert len(recent) == 1
    assert recent[0]["name"] == "Jan Kowalski"
    assert "email" not in recent[0]


def test_order_can_be_loaded_and_linked_to_crm_once(app):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    order = app.store.get_by_id(body["id"])
    assert order["email"] == "jan@example.com"
    assert order["lead_id"] is None
    assert order["complexity"] == "standard"
    assert json.loads(order["requirements"]) == {"pages": "Start, Oferta", "features": "Formularz"}
    lead_id = "12345678-1234-4234-8234-123456789abc"
    assert app.store.link_lead(body["id"], lead_id) is True
    assert app.store.link_lead(body["id"], "22345678-1234-4234-8234-123456789abc") is False
    assert app.store.get_by_id(body["id"])["lead_id"] == lead_id
    assert app.store.get_by_id("not-an-id") is None


def test_order_list_limit_is_bounded(app):
    for value in (0, 501, True, "100"):
        with pytest.raises(ValueError):
            app.store.list_recent(value)


@pytest.mark.parametrize("payload", [
    None,
    valid_payload(email="bad"),
    valid_payload(service="unknown"),
    valid_payload(service="website", detail="dashboard"),
    valid_payload(style="unsafe"),
    valid_payload(consent=False),
    valid_payload(name=" " * 101),
    valid_payload(description="x" * 1501),
    valid_payload(name=123),
])
def test_invalid_payloads_are_rejected(payload):
    if payload is None:
        with pytest.raises(ValueError):
            validate_order(None)
    else:
        with pytest.raises(ValueError):
            validate_order(payload)


def test_wrong_origin_is_rejected_without_storage(app):
    response, _ = request(app, valid_payload(), origin="https://attacker.example")
    assert response["status"] == "403 Forbidden"


def test_same_origin_is_accepted(app):
    response, _ = request(app, valid_payload(), origin="http://localhost:8765")
    assert response["status"] == "201 Created"


def test_wrong_content_type_is_rejected(app):
    response, _ = request(app, valid_payload(), content_type="text/plain")
    assert response["status"] == "415 Unsupported Media Type"


def test_oversized_body_is_rejected(app):
    body = b"x" * (16 * 1024 + 1)
    response, _ = request(app, raw=body)
    assert response["status"] == "413 Payload Too Large"


def test_invalid_json_is_rejected(app):
    response, _ = request(app, raw=b"{")
    assert response["status"] == "400 Bad Request"


def test_rate_limit_blocks_sixth_request(app):
    for _ in range(5):
        response, _ = request(app, valid_payload())
        assert response["status"] == "201 Created"
    response, _ = request(app, valid_payload())
    assert response["status"] == "429 Too Many Requests"


def test_health_endpoint_does_not_require_database_write(app):
    response, body = request(app, method="GET", path="/api/health")
    assert response["status"] == "200 OK"
    assert body == {"status": "ok"}


def test_unknown_path_and_method_are_rejected(app):
    response, _ = request(app, method="GET", path="/api/orders")
    assert response["status"] == "405 Method Not Allowed"
    response, _ = request(app, method="GET", path="/private")
    assert response["status"] == "404 Not Found"



@pytest.mark.parametrize("changes", [
    {"complexity": "extreme"},
    {"requirements": "not-an-object"},
    {"requirements": {"users": "administrator"}},
    {"requirements": {"pages": "x" * 501}},
])
def test_service_requirements_and_complexity_are_strictly_validated(changes):
    payload = valid_payload()
    payload.update(changes)
    with pytest.raises(ValueError):
        validate_order(payload)


def test_service_specific_requirements_are_accepted_for_app_and_automation():
    app_payload = valid_payload(service="app", detail="booking",
                                requirements={"users": "Klient i administrator", "workflow": "Rezerwacja terminu"})
    automation_payload = valid_payload(service="automation", detail="integration",
                                        requirements={"current_tools": "Arkusz i poczta", "trigger": "Nowy formularz"})
    assert validate_order(app_payload)["requirements"]["users"]
    assert validate_order(automation_payload)["requirements"]["trigger"]



def test_requirements_reject_control_characters():
    payload = valid_payload(requirements={"pages": "Start" + chr(0), "features": ""})
    with pytest.raises(ValueError):
        validate_order(payload)



@pytest.mark.parametrize(("complexity", "expected"), [
    ("simple", {"min_pln": 160, "max_pln": 320, "currency": "PLN"}),
    ("advanced", {"min_pln": 300, "max_pln": 600, "currency": "PLN"}),
])
def test_order_response_returns_complexity_adjusted_server_estimate(app, complexity, expected):
    response, body = request(app, valid_payload(complexity=complexity))
    assert response["status"] == "201 Created"
    assert body["estimate"] == expected



def test_order_status_workflow_has_guarded_transitions(app):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    order_id = body["id"]
    assert app.store.advance_status(order_id) == "reviewed"
    assert app.store.advance_status(order_id) == "proposal"
    assert app.store.advance_status(order_id) == "won"
    with pytest.raises(ValueError):
        app.store.advance_status(order_id)
    assert app.store.mark_lost(order_id) is False


def test_order_can_be_marked_lost_from_open_status(app):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    assert app.store.mark_lost(body["id"]) is True
    assert app.store.get_by_id(body["id"])["status"] == "lost"
    assert app.store.mark_lost(body["id"]) is False



def _valid_png():
    import struct
    return (
        bytes.fromhex("89504e470d0a1a0a")
        + struct.pack(">I", 13) + b"IHDR"
        + struct.pack(">II", 1, 1)
        + bytes((8, 6, 0, 0, 0)) + bytes(4)
        + bytes.fromhex("0000000049454e44ae426082")
    )



def _valid_jpeg(width=1, height=1):
    sof = (
        b"\xff\xc0" + (11).to_bytes(2, "big") + b"\x08"
        + height.to_bytes(2, "big") + width.to_bytes(2, "big")
        + b"\x01\x01\x11\x00"
    )
    return b"\xff\xd8" + sof + b"\xff\xd9"


def _webp_container(chunk_type, data):
    chunk = chunk_type + len(data).to_bytes(4, "little") + data
    if len(data) & 1:
        chunk += b"\x00"
    body = b"WEBP" + chunk
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def _valid_webp(width=1, height=1):
    data = bytes(4) + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    return _webp_container(b"VP8X", data)


def _valid_webp_vp8(width=1, height=1):
    data = bytes(3) + bytes.fromhex("9d012a") + width.to_bytes(2, "little") + height.to_bytes(2, "little")
    return _webp_container(b"VP8 ", data)


def _valid_webp_vp8l(width=1, height=1):
    bits = (width - 1) | ((height - 1) << 14)
    return _webp_container(b"VP8L", b"\x2f" + bits.to_bytes(4, "little"))

def test_reference_image_is_stored_privately_and_linked_to_order(app, tmp_path):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    order_id = body["id"]
    upload_response, upload_body = request(
        app, method="POST", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=_valid_png(),
    )
    assert upload_response["status"] == "201 Created"
    assert upload_body["attachment"]["mime"] == "image/png"
    order = app.store.get_by_id(order_id)
    stored = tmp_path / order["attachment_path"]
    assert stored.is_file()
    assert stored.read_bytes() == _valid_png()
    assert order["attachment_bytes"] == len(_valid_png())
    assert order["attachment_sha256"] == upload_body["attachment"]["sha256"]
    assert order["attachment_path"].startswith("order_uploads/")
    if __import__("os").name == "posix":
        assert stored.stat().st_mode & 0o777 == 0o600


def test_reference_upload_rejects_mime_spoofing_and_duplicate_files(app):
    response, body = request(app, valid_payload())
    order_id = body["id"]
    bad_response, _ = request(
        app, method="POST", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=b"not a png",
    )
    assert bad_response["status"] == "400 Bad Request"
    good_response, _ = request(
        app, method="POST", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=_valid_png(),
    )
    assert good_response["status"] == "201 Created"
    duplicate_response, _ = request(
        app, method="POST", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=_valid_png(),
    )
    assert duplicate_response["status"] == "400 Bad Request"


def test_reference_upload_checks_origin_size_and_has_no_public_read_route(app):
    response, body = request(app, valid_payload())
    order_id = body["id"]
    wrong_origin, _ = request(
        app, method="POST", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=_valid_png(), origin="https://attacker.example",
    )
    assert wrong_origin["status"] == "403 Forbidden"
    too_large, _ = request(
        app, method="POST", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=b"x" * (5 * 1024 * 1024 + 1),
    )
    assert too_large["status"] == "413 Payload Too Large"
    read_response, _ = request(
        app, method="GET", path=f"/api/orders/{order_id}/reference",
        content_type="image/png", raw=b"",
    )
    assert read_response["status"] == "405 Method Not Allowed"



def test_order_and_reference_upload_have_separate_rate_limit_buckets(app):
    order_ids = []
    for _ in range(5):
        response, body = request(app, valid_payload())
        assert response["status"] == "201 Created"
        order_ids.append(body["id"])
    upload_response, _ = request(
        app, method="POST", path=f"/api/orders/{order_ids[0]}/reference",
        content_type="image/png", raw=_valid_png(),
    )
    assert upload_response["status"] == "201 Created"



def test_order_store_migrates_existing_stage_one_database(tmp_path):
    import sqlite3
    path = tmp_path / "legacy-orders.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE order_requests (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL,
            service TEXT NOT NULL, detail TEXT NOT NULL, style TEXT NOT NULL,
            description TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT NOT NULL
        )""")
    store = OrderStore(path)
    with closing(sqlite3.connect(path)) as db, db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(order_requests)")}
    assert {"lead_id", "complexity", "requirements", "estimate_min_minor",
            "estimate_max_minor", "attachment_path", "attachment_mime",
            "attachment_sha256", "attachment_bytes"} <= columns
    assert store.list_recent() == []



def test_concurrent_reference_uploads_are_atomic_and_leave_no_orphan_files(app):
    from concurrent.futures import ThreadPoolExecutor

    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    order_id = body["id"]

    def upload():
        try:
            return app.store.attach_reference(order_id, _valid_png(), "image/png")
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: upload(), range(2)))

    assert sum(result is not None for result in results) == 1
    order = app.store.get_by_id(order_id)
    assert order["attachment_path"] is not None
    files = list(app.store.upload_dir.glob("*.png"))
    assert len(files) == 1
    assert files[0].name in order["attachment_path"]



def test_order_rate_limiter_rejects_new_clients_when_bucket_cap_is_reached(app):
    from security.rate_limiter import SlidingWindowRateLimiter

    class Clock:
        now = 100.0
        def __call__(self):
            return self.now

    clock = Clock()
    app._rate_limiter = SlidingWindowRateLimiter(
        limit=1, window_seconds=10, max_keys=1, clock=clock,
    )
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.1"}) is True
    # The second address is denied; the first client's active bucket is not evicted.
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.2"}) is False
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.1"}) is False
    assert app._rate_limiter.active_keys() == 1


def test_order_rate_limiter_reclaims_only_expired_clients(app):
    from security.rate_limiter import SlidingWindowRateLimiter

    class Clock:
        now = 100.0
        def __call__(self):
            return self.now

    clock = Clock()
    app._rate_limiter = SlidingWindowRateLimiter(
        limit=1, window_seconds=10, max_keys=1, clock=clock,
    )
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.1"}) is True
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.2"}) is False
    clock.now += 10.1
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.2"}) is True
    assert app._rate_limiter.active_keys() == 1


def test_order_rate_limiter_fails_closed_when_clock_is_invalid(app):
    app._rate_limiter = __import__("security.rate_limiter", fromlist=["SlidingWindowRateLimiter"]).SlidingWindowRateLimiter(
        limit=5, window_seconds=900, clock=lambda: float("nan"),
    )
    assert app._check_rate_limit({"REMOTE_ADDR": "198.51.100.1"}) is False


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits are not portable.")
def test_order_store_rejects_symlink_upload_directory_without_changing_external_permissions(tmp_path):
    import stat

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    external_dir = tmp_path / "external-uploads"
    external_dir.mkdir()
    external_dir.chmod(0o755)
    upload_link = data_dir / "order_uploads"
    try:
        upload_link.symlink_to(external_dir, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are unavailable for this account/platform.")

    before_mode = stat.S_IMODE(external_dir.stat().st_mode)
    with pytest.raises(ValueError, match="nie może być dowiązaniem symbolicznym"):
        OrderStore(data_dir / "orders.db")

    assert stat.S_IMODE(external_dir.stat().st_mode) == before_mode
    assert not (external_dir / "reference.png").exists()
    assert not (data_dir / "orders.db").exists()


@pytest.mark.parametrize(("mime", "raw"), [
    ("image/jpeg", _valid_jpeg()),
    ("image/webp", _valid_webp()),
    ("image/webp", _valid_webp_vp8()),
    ("image/webp", _valid_webp_vp8l()),
])
def test_reference_upload_accepts_jpeg_and_webp_headers_with_bounded_dimensions(app, mime, raw):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    uploaded, metadata = request(
        app, method="POST", path=f"/api/orders/{body['id']}/reference",
        content_type=mime, raw=raw,
    )
    assert uploaded["status"] == "201 Created"
    assert metadata["attachment"]["mime"] == mime


@pytest.mark.parametrize(("mime", "raw"), [
    ("image/jpeg", _valid_jpeg(5000, 5000)),
    ("image/webp", _valid_webp(5000, 5000)),
    ("image/webp", _valid_webp_vp8(5000, 5000)),
    ("image/webp", _valid_webp_vp8l(5000, 5000)),
])
def test_reference_upload_rejects_jpeg_and_webp_excessive_dimensions(app, mime, raw):
    response, body = request(app, valid_payload())
    assert response["status"] == "201 Created"
    uploaded, _ = request(
        app, method="POST", path=f"/api/orders/{body['id']}/reference",
        content_type=mime, raw=raw,
    )
    assert uploaded["status"] == "400 Bad Request"
    assert list(app.store.upload_dir.glob("*.jpg")) == []
    assert list(app.store.upload_dir.glob("*.webp")) == []



def test_order_store_has_composite_index_for_notification_cursor(tmp_path):
    store = OrderStore(tmp_path / "orders.db")
    with store._connection() as db:
        indexes = {
            row["name"]: [column["name"] for column in db.execute(f"PRAGMA index_info({row['name']})")]
            for row in db.execute("PRAGMA index_list(order_requests)")
        }
    assert indexes["idx_order_requests_created_id"] == ["created_at", "id"]
