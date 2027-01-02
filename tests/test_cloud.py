from __future__ import annotations
import hashlib
import io,json
import pytest
from api.cloud import CloudApp,CloudConfigError,CloudStore,password_hash,password_verify,token_hash,valid_email,is_public_https_origin
from api.cloud_client import AstraCloudClient

def test_password_hash_and_verify():
    a=password_hash("strong-password-123"); b=password_hash("strong-password-123")
    assert a!=b and password_verify("strong-password-123",a)
    assert not password_verify("wrong-password",a)

def test_password_verify_rejects_unbounded_inputs_before_running_pbkdf2(monkeypatch):
    import api.cloud as cloud

    encoded = password_hash("strong-password-123")
    monkeypatch.setattr(cloud.hashlib, "pbkdf2_hmac",
                        lambda *args, **kwargs: pytest.fail("KDF must not run for oversized input"))
    assert not password_verify("x" * 257, encoded)
    assert not password_verify("short", encoded)
    assert not password_verify(None, encoded)


def test_unknown_cloud_login_uses_dummy_password_hash(monkeypatch):
    import api.cloud as cloud

    class MissingUserStore:
        def find_user(self, email):
            return None

    observed = []
    monkeypatch.setattr(cloud, "password_verify",
                        lambda password, encoded: observed.append((password, encoded)) or False)
    app = CloudApp(MissingUserStore(), allowed_origin=None, secure_cookie=False)
    payload = json.dumps({"email": "missing@example.test", "password": "valid-password-123"}).encode()
    status = {}

    def start(value, headers):
        status["value"] = value

    body = app({
        "PATH_INFO": "/api/cloud/login", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(payload)), "CONTENT_TYPE": "application/json",
        "REMOTE_ADDR": "192.0.2.40", "wsgi.input": io.BytesIO(payload),
    }, start)[0]
    assert status["value"].startswith("401")
    assert json.loads(body)["error"] == "invalid_credentials"
    assert observed and observed[0][1] == cloud._DUMMY_PASSWORD_HASH
@pytest.mark.parametrize("value",["","x","a@b",None,"x"*255])
def test_email_validation(value):
    with pytest.raises(ValueError): valid_email(value)
def test_cloud_store_requires_postgresql():
    with pytest.raises(CloudConfigError): CloudStore("sqlite:///tmp/a.db")
def test_cloud_health_checks_database_dependency():
    class HealthyStore:
        def healthcheck(self): return True
    class UnhealthyStore:
        def healthcheck(self): raise RuntimeError("database unavailable")
    status={}
    def start(s,h): status["s"]=s
    body=CloudApp(HealthyStore(),allowed_origin=None,secure_cookie=False)(
        {"PATH_INFO":"/healthz","REQUEST_METHOD":"GET"},start)[0]
    assert status["s"].startswith("200") and json.loads(body)["service"]=="astra-cloud"
    body=CloudApp(UnhealthyStore(),allowed_origin=None,secure_cookie=False)(
        {"PATH_INFO":"/healthz","REQUEST_METHOD":"GET"},start)[0]
    assert status["s"].startswith("503") and json.loads(body)["status"]=="unavailable"
def test_cross_origin_rejected():
    app=CloudApp(object(),allowed_origin=None,secure_cookie=False); status={}
    def start(s,h): status["s"]=s
    env={"PATH_INFO":"/api/cloud/login","REQUEST_METHOD":"POST","HTTP_ORIGIN":"https://evil.example","CONTENT_LENGTH":"2","CONTENT_TYPE":"application/json","wsgi.input":io.BytesIO(b"{}")}
    body=app(env,start)[0]
    assert status["s"].startswith("403") and json.loads(body)["error"]=="origin_rejected"
def test_client_requires_https():
    with pytest.raises(ValueError): AstraCloudClient("http://example.com")
    with pytest.raises(ValueError): AstraCloudClient("https://user:pass@example.com")
def test_auth_attempts_are_bounded_per_ip_and_account():
    app=CloudApp(object(),allowed_origin=None,secure_cookie=False); env={"REMOTE_ADDR":"192.0.2.10"}
    assert all(app.allow_auth(env,"test@example.com") for _ in range(10))
    assert not app.allow_auth(env,"test@example.com")
    assert app.allow_auth(env,"other@example.com")
def test_cloud_site_serves_marketing_configurator_and_panel():
    from api.cloud_server import CloudSite
    app=CloudSite(lambda env,start: [])
    for path in ("/","/cloud-index.html","/panel/","/panel/panel.js","/zamowienie/","/app.js","/styles.css","/cloud-oferta.html","/cloud-realizacje.html","/cloud-proces.html","/cloud-wycena.html","/cloud-faq.html"):
        status={}
        def start(value,headers): status["value"]=value
        body=app({"PATH_INFO":path,"REQUEST_METHOD":"GET"},start)
        assert status["value"].startswith("200"), path
        assert body and body[0], path
def test_cloud_server_fails_closed_without_database(monkeypatch):
    from api.cloud_server import create_app
    monkeypatch.delenv("DATABASE_URL",raising=False)
    with pytest.raises(CloudConfigError): create_app()

def test_public_registration_is_disabled_by_default():
    app=CloudApp(object(),allowed_origin=None,secure_cookie=False)
    status={}
    def start(value,headers): status["value"]=value
    body=app({"PATH_INFO":"/api/cloud/register","REQUEST_METHOD":"POST",
              "CONTENT_LENGTH":"2","CONTENT_TYPE":"application/json",
              "wsgi.input":io.BytesIO(b"{}")},start)[0]
    assert status["value"].startswith("503")
    assert json.loads(body)["error"]=="registration_disabled"

def test_remote_postgres_requires_tls():
    remote = CloudStore("postgresql://user:secret@db.example.test/astra")
    assert "sslmode=require" in remote.url
    assert "sslmode=require" in CloudStore(
        "postgresql://user:secret@db.example.test/astra?sslmode=require"
    ).url
    with pytest.raises(CloudConfigError):
        CloudStore("postgresql://user:secret@db.example.test/astra?sslmode=disable")
    assert "sslmode=" not in CloudStore(
        "postgresql://postgres:postgres@localhost:5432/astra_test"
    ).url

def test_cloud_server_requires_admin_and_https_origin(monkeypatch):
    from api.cloud_server import create_app
    monkeypatch.setenv("DATABASE_URL","postgresql://postgres:postgres@localhost:5432/astra_test")
    monkeypatch.delenv("ASTRA_ADMIN_EMAIL",raising=False)
    monkeypatch.delenv("ASTRA_ADMIN_PASSWORD",raising=False)
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGIN","https://astra.example")
    with pytest.raises(CloudConfigError):
        create_app()
    monkeypatch.setenv("ASTRA_ADMIN_EMAIL","admin@example.test")
    monkeypatch.setenv("ASTRA_ADMIN_PASSWORD","strong-admin-password-123")
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGIN","http://astra.example")
    with pytest.raises(CloudConfigError):
        create_app()
    monkeypatch.setenv("ASTRA_ALLOWED_ORIGIN","https://user@astra.example")
    with pytest.raises(CloudConfigError):
        create_app()


def test_cloud_worker_builds_bounded_deterministic_review_brief():
    from api.cloud_worker import review_order
    result = review_order({
        "service": "website", "detail": "landing", "style": "modern",
        "description": "Small company landing page", "requirements": {"pages": "Start, Kontakt", "features": "Formularz kontaktowy"},
        "complexity": "simple", "estimate_min_minor": 10000, "estimate_max_minor": 20000,
    })
    assert result["kind"] == "order_intake_review"
    assert result["missing_information"] == []
    assert result["next_action"] == "prepare_human_approved_proposal"
    assert result["execution_policy"] == "no_customer_code_execution_no_ai_no_external_contact"


@pytest.mark.parametrize("payload", [
    {"service": "unknown", "detail": "x", "style": "x", "description": "", "requirements": {}, "complexity": "simple", "estimate_min_minor": 0, "estimate_max_minor": 0},
    {"service": "website", "detail": "landing", "style": "modern", "description": "", "requirements": [], "complexity": "simple", "estimate_min_minor": 0, "estimate_max_minor": 0},
    {"service": "website", "detail": "landing", "style": "modern", "description": "", "requirements": {"pages": "Start", "features": "Form"}, "complexity": "simple", "estimate_min_minor": 20, "estimate_max_minor": 10},
])
def test_cloud_worker_rejects_invalid_review_payloads(payload):
    from api.cloud_worker import review_order
    with pytest.raises(ValueError):
        review_order(payload)


def test_cloud_worker_run_once_completes_only_claimed_jobs():
    from api.cloud_worker import run_once
    class FakeStore:
        def __init__(self):
            self.completed = None
            self.failed = None
        def claim_job(self, worker_id):
            return {"id": "job-1", "job_type": "order_intake_review", "payload": {
                "service": "website", "detail": "landing", "style": "modern",
                "description": "A landing page", "requirements": {"pages": "Start", "features": "Formularz"},
                "complexity": "simple", "estimate_min_minor": 100, "estimate_max_minor": 200,
            }}
        def complete_job(self, job_id, worker_id, result):
            self.completed = (job_id, worker_id, result)
            return True
        def fail_job(self, job_id, worker_id, error):
            self.failed = (job_id, worker_id, error)
            return True
    store = FakeStore()
    assert run_once(store, "worker-test") is True
    assert store.completed[0:2] == ("job-1", "worker-test")
    assert store.completed[2]["kind"] == "order_intake_review"
    assert store.failed is None


def test_cloud_worker_uses_current_tools_field_for_automation():
    from api.cloud_worker import review_order
    result = review_order({
        "service": "automation", "detail": "workflow", "style": "modern",
        "description": "Sync two systems", "requirements": {"current_tools": "CRM", "trigger": "new lead"},
        "complexity": "standard", "estimate_min_minor": 100, "estimate_max_minor": 200,
    })
    assert result["missing_information"] == []


@pytest.mark.parametrize("changes", [
    {"detail": "unknown"},
    {"style": "neon"},
    {"complexity": "extreme"},
    {"requirements": {"pages": "Start", "features": ["form"]}},
    {"requirements": {"pages": "Start", "features": "Form", "extra": "value"}},
    {"description": "x" * 1501},
    {"estimate_min_minor": True},
    {"estimate_max_minor": 10000001},
])
def test_cloud_worker_rejects_out_of_schema_values(changes):
    from api.cloud_worker import review_order
    payload = {
        "service": "website", "detail": "landing", "style": "modern",
        "description": "Landing page", "requirements": {"pages": "Start", "features": "Form"},
        "complexity": "simple", "estimate_min_minor": 100, "estimate_max_minor": 200,
    }
    payload.update(changes)
    with pytest.raises(ValueError):
        review_order(payload)


def test_cloud_worker_marks_blank_requirements_for_manual_review():
    from api.cloud_worker import review_order
    result = review_order({
        "service": "website", "detail": "landing", "style": "modern",
        "description": "", "requirements": {"pages": " ", "features": ""},
        "complexity": "simple", "estimate_min_minor": 100, "estimate_max_minor": 200,
    })
    assert result["missing_information"] == ["pages", "features"]
    assert result["next_action"] == "manual_scope_review"


def test_cloud_worker_loop_waits_when_queue_is_empty():
    import threading
    from api.cloud_worker import run_worker_loop

    class FakeStore:
        recovered = 0
        def recover_expired_jobs(self):
            self.recovered += 1
        def claim_job(self, worker_id):
            return None

    class StopAfterWait:
        waited = False
        def is_set(self):
            return self.waited
        def wait(self, seconds):
            assert seconds == 5
            self.waited = True

    store = FakeStore()
    run_worker_loop(store, "worker-test", StopAfterWait(), 5)
    assert store.recovered == 1


def test_authenticated_cloud_orders_get_is_read_only(monkeypatch):
    from api.cloud import CloudApp
    from api import cloud_worker

    class FakeStore:
        def list_orders(self, user):
            return []

    store = FakeStore()
    user = {"id": "customer-1", "email": "customer@example.test", "role": "customer"}
    calls = []
    monkeypatch.setattr(
        cloud_worker, "process_pending_job",
        lambda current_store, worker_id, order_id=None: calls.append((current_store, order_id)) or False,
    )
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    app.user = lambda env: (user, "session-token")
    status = {}
    body = app({"PATH_INFO": "/api/cloud/orders", "REQUEST_METHOD": "GET"},
               lambda value, headers: status.update(value=value))
    assert status["value"].startswith("200")
    assert json.loads(body[0]) == {"orders": []}
    assert calls == []


def test_cloud_worker_process_pending_job_claims_only_requested_order():
    from api.cloud_worker import process_pending_job

    class FakeStore:
        def recover_expired_jobs(self):
            return 0
        def claim_job(self, worker_id, order_id=None):
            assert worker_id == "request-worker"
            assert order_id == "order-1"
            return {"id": "job-1", "job_type": "order_intake_review", "payload": {
                "service": "website", "detail": "landing", "style": "modern",
                "description": "A landing page", "requirements": {"pages": "Start", "features": "Form"},
                "complexity": "simple", "estimate_min_minor": 100, "estimate_max_minor": 200,
            }}
        def complete_job(self, job_id, worker_id, result):
            return job_id == "job-1" and worker_id == "request-worker" and result["kind"] == "order_intake_review"
        def fail_job(self, job_id, worker_id, error):
            raise AssertionError("valid intake job should not fail")

    assert process_pending_job(FakeStore(), "request-worker", "order-1") is True


def test_cloud_site_rejects_traversal_and_non_read_methods():
    from api.cloud_server import CloudSite
    app = CloudSite(lambda env, start: [])
    for path in ("/../PROJECT_STATE.md", "/panel/../PROJECT_STATE.md", "/%2e%2e/PROJECT_STATE.md"):
        status = {}
        body = app({"PATH_INFO": path, "REQUEST_METHOD": "GET"}, lambda value, headers: status.update(value=value))
        assert status["value"].startswith("404")
        assert body
    status = {}
    app({"PATH_INFO": "/", "REQUEST_METHOD": "POST"}, lambda value, headers: status.update(value=value))
    assert status["value"].startswith("405")


def test_cloud_order_submission_is_rate_limited_per_customer():
    from api.cloud import CloudApp

    class FakeStore:
        created = 0
        def create_order(self, user, payload, estimate):
            self.created += 1
            return "00000000-0000-4000-8000-000000000001"
        def recover_expired_jobs(self):
            return 0
        def claim_job(self, worker_id, order_id=None):
            return None

    store = FakeStore()
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    user = {"id": "customer-1", "email": "customer@example.test", "role": "customer"}
    app.user = lambda env: (user, "session-token")
    app.csrf = lambda env, current: None
    payload = {
        "name": "Customer", "email": "customer@example.test", "service": "website",
        "detail": "landing", "style": "modern", "description": "Landing page",
        "complexity": "simple", "requirements": {"pages": "Start", "features": "Contact form"},
        "consent": True,
    }
    for _ in range(10):
        status = {}
        raw = json.dumps(payload).encode()
        app({"PATH_INFO": "/api/cloud/orders", "REQUEST_METHOD": "POST",
             "CONTENT_LENGTH": str(len(raw)), "CONTENT_TYPE": "application/json",
             "REMOTE_ADDR": "192.0.2.44", "wsgi.input": io.BytesIO(raw)},
            lambda value, headers: status.update(value=value))
        assert status["value"].startswith("201")
    status = {}
    raw = json.dumps(payload).encode()
    app({"PATH_INFO": "/api/cloud/orders", "REQUEST_METHOD": "POST",
         "CONTENT_LENGTH": str(len(raw)), "CONTENT_TYPE": "application/json",
         "REMOTE_ADDR": "192.0.2.44", "wsgi.input": io.BytesIO(raw)},
        lambda value, headers: status.update(value=value))
    assert status["value"].startswith("429")
    assert store.created == 10


def test_cloud_worker_on_demand_failure_is_recorded_for_retry():
    from api.cloud_worker import process_pending_job

    class FakeStore:
        recovered = 0
        failed = None
        def recover_expired_jobs(self):
            self.recovered += 1
        def claim_job(self, worker_id, order_id=None):
            return {"id": "job-bad", "job_type": "order_intake_review", "payload": {
                "service": "website", "detail": "not-allowed", "style": "modern",
                "description": "", "requirements": {"pages": "", "features": ""},
                "complexity": "simple", "estimate_min_minor": 0, "estimate_max_minor": 0,
            }}
        def fail_job(self, job_id, worker_id, error):
            self.failed = (job_id, worker_id, error)
            return True

    store = FakeStore()
    assert process_pending_job(store, "request-worker", "order-bad") is False
    assert store.recovered == 1
    assert store.failed == ("job-bad", "request-worker", "ValueError")



def test_storefront_order_api_alias_creates_order(monkeypatch):
    from api import cloud_worker

    class FakeStore:
        created = None
        def create_order(self, user, payload, estimate):
            self.created = (user, payload, estimate)
            return "00000000-0000-4000-8000-000000000001"

    store = FakeStore()
    user = {"id": "customer-1", "tenant_id": "tenant-1", "email": "customer@example.test", "role": "customer"}
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    app.user = lambda env: (user, "session-token")
    app.csrf = lambda env, current: None
    monkeypatch.setattr(cloud_worker, "process_pending_job", lambda *args, **kwargs: True)
    payload = {
        "name": "Customer", "email": "customer@example.test", "service": "website",
        "detail": "landing", "style": "modern", "description": "Landing page",
        "complexity": "simple", "requirements": {"pages": "Start", "features": "Contact form"},
        "consent": True,
    }
    raw = json.dumps(payload).encode()
    status = {}
    body = app({
        "PATH_INFO": "/api/orders", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)), "CONTENT_TYPE": "application/json",
        "wsgi.input": io.BytesIO(raw),
    }, lambda value, headers: status.update(value=value))
    result = json.loads(body[0])
    assert status["value"].startswith("201")
    assert result["id"] == "00000000-0000-4000-8000-000000000001"
    assert result["status"] == "reviewed"
    assert store.created is not None



def test_stripe_webhook_without_secret_fails_closed(monkeypatch):
    from api.cloud import CloudApp
    monkeypatch.delenv("STRIPE_WEBHOOK_SECRET", raising=False)
    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    status = {}
    def start(value, headers):
        status["value"] = value
    body = app({
        "PATH_INFO": "/api/cloud/stripe/webhook", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": "2", "wsgi.input": io.BytesIO(b"{}"),
    }, start)[0]
    assert status["value"].startswith("503")
    assert json.loads(body)["error"] == "payments_not_configured"


def test_stripe_checkout_endpoint_rejects_customer_role(monkeypatch):
    from api.cloud import CloudApp, token_hash
    class FakeStore:
        def session_get(self, token):
            return {"id": "customer-id", "tenant_id": "tenant-id", "email": "customer@example.test",
                    "role": "customer", "csrf_hash": token_hash("b" * 43)}
    app = CloudApp(FakeStore(), allowed_origin=None, secure_cookie=True)
    raw = json.dumps({"amount_minor": 12500}).encode()
    status = {}
    def start(value, headers):
        status["value"] = value
    body = app({
        "PATH_INFO": "/api/cloud/orders/87654321-4321-4321-8321-210987654321/checkout",
        "REQUEST_METHOD": "POST", "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json", "HTTP_COOKIE": "astra_session=" + "a" * 43,
        "HTTP_X_CSRF_TOKEN": "b" * 43, "wsgi.input": io.BytesIO(raw),
    }, start)[0]
    assert status["value"].startswith("403")
    assert json.loads(body)["error"] == "admin_required"



def test_public_lead_submission_is_saved_without_customer_account():
    from api.cloud import CloudApp
    class FakeStore:
        created = None
        def create_public_lead(self, payload, estimate):
            self.created = (payload, estimate)
            return "00000000-0000-4000-8000-000000000001"
    store = FakeStore()
    app = CloudApp(store, allowed_origin="https://astra.example", secure_cookie=True)
    payload = {
        "name":"Guest Customer","email":"guest@example.test","service":"website","detail":"landing",
        "style":"modern","description":"A landing page","complexity":"simple",
        "requirements":{"pages":"Start","features":"Contact form"},"consent":True,
    }
    raw=json.dumps(payload).encode()
    status={}
    body=app({
        "PATH_INFO":"/api/cloud/public-leads","REQUEST_METHOD":"POST",
        "CONTENT_LENGTH":str(len(raw)),"CONTENT_TYPE":"application/json",
        "HTTP_ORIGIN":"https://astra.example","REMOTE_ADDR":"192.0.2.88",
        "wsgi.input":io.BytesIO(raw),
    },lambda value,headers:status.update(value=value))[0]
    result=json.loads(body)
    assert status["value"].startswith("201")
    assert result["status"]=="received"
    assert result["id"]=="00000000-0000-4000-8000-000000000001"
    assert store.created[0]["email"]=="guest@example.test"
    assert store.created[1][0]>0


def test_public_lead_rejects_missing_or_foreign_origin_and_invalid_consent():
    from api.cloud import CloudApp
    class FakeStore:
        def create_public_lead(self,*args): raise AssertionError("must not store rejected input")
    app=CloudApp(FakeStore(),allowed_origin="https://astra.example",secure_cookie=True)
    payload={"name":"Guest","email":"guest@example.test","service":"website","detail":"landing",
        "style":"modern","description":"","complexity":"simple","requirements":{"pages":"Start","features":"Form"},"consent":True}
    for origin in (None,"https://attacker.example"):
        raw=json.dumps(payload).encode(); status={}
        env={"PATH_INFO":"/api/cloud/public-leads","REQUEST_METHOD":"POST","CONTENT_LENGTH":str(len(raw)),
             "CONTENT_TYPE":"application/json","REMOTE_ADDR":"192.0.2.89","wsgi.input":io.BytesIO(raw)}
        if origin: env["HTTP_ORIGIN"]=origin
        app(env,lambda value,headers:status.update(value=value))
        assert status["value"].startswith("403")
    payload["consent"]=False; raw=json.dumps(payload).encode(); status={}
    app({"PATH_INFO":"/api/cloud/public-leads","REQUEST_METHOD":"POST","CONTENT_LENGTH":str(len(raw)),
         "CONTENT_TYPE":"application/json","HTTP_ORIGIN":"https://astra.example","REMOTE_ADDR":"192.0.2.90",
         "wsgi.input":io.BytesIO(raw)},lambda value,headers:status.update(value=value))
    assert status["value"].startswith("400")


def test_public_leads_admin_endpoint_is_role_restricted():
    from api.cloud import CloudApp
    class FakeStore:
        def list_public_leads(self,user):
            if user["role"]!="admin": raise PermissionError("admin_required")
            return [{"id":"lead-1"}]
    app=CloudApp(FakeStore(),allowed_origin=None,secure_cookie=False)
    for role,expected in (("customer","403"),("admin","200")):
        app.user=lambda env,role=role:({"id":"u","tenant_id":"t","email":"u@example.test","role":role},"token")
        status={}
        body=app({"PATH_INFO":"/api/cloud/leads","REQUEST_METHOD":"GET"},lambda value,headers:status.update(value=value))[0]
        assert status["value"].startswith(expected)
        if role=="admin": assert json.loads(body)["leads"]==[{"id":"lead-1"}]


def test_auth_rate_limiter_does_not_evict_active_accounts_when_key_capacity_is_full():
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._auth_limiter = SlidingWindowRateLimiter(limit=1, window_seconds=900, max_keys=1)
    env = {"REMOTE_ADDR": "192.0.2.10"}
    assert app.allow_auth(env, "first@example.test") is True
    assert app.allow_auth(env, "second@example.test") is False
    assert app.allow_auth(env, "first@example.test") is False


def test_auth_rate_limiter_enforces_source_ip_budget_across_rotating_accounts():
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._auth_limiter = SlidingWindowRateLimiter(limit=100, window_seconds=900, max_keys=10)
    app._auth_ip_limiter = SlidingWindowRateLimiter(limit=2, window_seconds=900, max_keys=10)
    env = {"REMOTE_ADDR": "192.0.2.20"}
    assert app.allow_auth(env, "first@example.test") is True
    assert app.allow_auth(env, "second@example.test") is True
    assert app.allow_auth(env, "third@example.test") is False


def test_blocked_source_ip_cannot_exhaust_account_bucket_capacity():
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._auth_limiter = SlidingWindowRateLimiter(limit=10, window_seconds=900, max_keys=2)
    app._auth_ip_limiter = SlidingWindowRateLimiter(limit=1, window_seconds=900, max_keys=10)

    attacker_ip = {"REMOTE_ADDR": "192.0.2.30"}
    assert app.allow_auth(attacker_ip, "first-attacker@example.test") is True
    assert app.allow_auth(attacker_ip, "rotated-attacker@example.test") is False
    assert app._auth_limiter.active_keys() == 1

    # A new source IP can still allocate the remaining account bucket.
    assert app.allow_auth({"REMOTE_ADDR": "192.0.2.31"}, "legitimate@example.test") is True
    assert app._auth_limiter.active_keys() == 2


def test_auth_rate_limiter_enforces_account_budget_across_rotating_source_ips():
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._auth_limiter = SlidingWindowRateLimiter(limit=2, window_seconds=900, max_keys=10)
    app._auth_ip_limiter = SlidingWindowRateLimiter(limit=100, window_seconds=900, max_keys=10)
    assert app.allow_auth({"REMOTE_ADDR": "192.0.2.21"}, "shared@example.test") is True
    assert app.allow_auth({"REMOTE_ADDR": "192.0.2.22"}, "shared@example.test") is True
    assert app.allow_auth({"REMOTE_ADDR": "192.0.2.23"}, "shared@example.test") is False

def test_paypal_checkout_validates_public_base_url_before_creating_payment_request(monkeypatch):
    from api.cloud import CloudApp, token_hash

    monkeypatch.delenv("ASTRA_PUBLIC_BASE_URL", raising=False)

    class FakeStore:
        created = False

        def session_get(self, token):
            return {"id": "admin-id", "tenant_id": "tenant-id", "email": "admin@example.test",
                    "role": "admin", "csrf_hash": token_hash("b" * 43)}

        def create_payment_request(self, user, order_id, amount_minor):
            self.created = True
            raise AssertionError("payment request must not be created before checkout configuration is validated")

    store = FakeStore()
    app = CloudApp(store, allowed_origin=None, secure_cookie=True)
    raw = json.dumps({"amount_minor": 12500}).encode()
    status = {}

    def start(value, headers):
        status["value"] = value

    body = app({
        "PATH_INFO": "/api/cloud/orders/87654321-4321-4321-8321-210987654321/checkout",
        "REQUEST_METHOD": "POST", "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json", "HTTP_COOKIE": "astra_session=" + "a" * 43,
        "HTTP_X_CSRF_TOKEN": "b" * 43, "wsgi.input": io.BytesIO(raw),
    }, start)[0]
    assert status["value"].startswith("503")
    assert json.loads(body)["error"] == "checkout_not_configured"
    assert store.created is False

def test_public_lead_rate_limit_is_per_source_ip_not_global():
    from api.cloud import CloudApp

    class FakeStore:
        created = 0
        def create_public_lead(self, payload, estimate):
            self.created += 1
            return f"00000000-0000-4000-8000-{self.created:012d}"

    store = FakeStore()
    app = CloudApp(store, allowed_origin="https://astra.example", secure_cookie=True)
    payload = {
        "name": "Guest Customer", "email": "guest@example.test", "service": "website",
        "detail": "landing", "style": "modern", "description": "A landing page",
        "complexity": "simple", "requirements": {"pages": "Start", "features": "Contact form"},
        "consent": True,
    }

    def submit(remote_addr):
        raw = json.dumps(payload).encode()
        status = {}
        body = app({
            "PATH_INFO": "/api/cloud/public-leads", "REQUEST_METHOD": "POST",
            "CONTENT_LENGTH": str(len(raw)), "CONTENT_TYPE": "application/json",
            "HTTP_ORIGIN": "https://astra.example", "REMOTE_ADDR": remote_addr,
            "wsgi.input": io.BytesIO(raw),
        }, lambda value, headers: status.update(value=value))
        return status["value"], json.loads(body[0])

    for _ in range(10):
        status, _ = submit("192.0.2.100")
        assert status.startswith("201")
    status, result = submit("192.0.2.100")
    assert status.startswith("429")
    assert result["error"] == "rate_limited"

    # One visitor reaching their per-IP budget must not block another visitor.
    status, result = submit("192.0.2.101")
    assert status.startswith("201")
    assert result["status"] == "received"
    assert store.created == 11

def test_public_lead_rate_limit_canonicalizes_ipv6_source_addresses():
    from api.cloud import CloudApp
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._public_lead_ip_limiter = SlidingWindowRateLimiter(limit=1, window_seconds=900, max_keys=10)
    assert app.allow_public_lead({"REMOTE_ADDR": "2001:0db8:0000:0000:0000:0000:0000:0001"}) is True
    # The compressed spelling is the same IPv6 peer and cannot obtain a fresh bucket.
    assert app.allow_public_lead({"REMOTE_ADDR": "2001:db8::1"}) is False


def test_public_lead_invalid_or_missing_peer_address_uses_safe_shared_bucket():
    from api.cloud import CloudApp
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._public_lead_ip_limiter = SlidingWindowRateLimiter(limit=1, window_seconds=900, max_keys=10)
    assert app.allow_public_lead({}) is True
    assert app.allow_public_lead({"REMOTE_ADDR": "not-an-ip"}) is False
    assert app.allow_public_lead({"REMOTE_ADDR": None}) is False



def test_malformed_session_cookie_is_rejected_without_database_lookup():
    class Store:
        called = False
        def session_get(self, token):
            self.called = True
            raise AssertionError("malformed cookie must not reach the store")

    store = Store()
    app = CloudApp(store, allowed_origin=None, secure_cookie=True)
    status = {}
    body = app({
        "PATH_INFO": "/api/cloud/me", "REQUEST_METHOD": "GET",
        "HTTP_COOKIE": "astra_session=" + ("ą" * 43),
    }, lambda value, headers: status.update(value=value))[0]
    assert status["value"].startswith("401")
    assert json.loads(body)["error"] == "authentication_required"
    assert store.called is False


@pytest.mark.parametrize("csrf_value", ["", "ą" * 43, "x" * 42, "x" * 44, "bad token"])
def test_malformed_csrf_header_is_a_permission_failure(csrf_value):
    from api.cloud import CloudApp

    app = CloudApp(object(), allowed_origin=None, secure_cookie=True)
    with pytest.raises(PermissionError):
        app.csrf({"HTTP_X_CSRF_TOKEN": csrf_value}, {"csrf_hash": token_hash("b" * 43)})


def test_valid_base64url_session_and_csrf_tokens_keep_existing_contract():
    from api.cloud import CloudApp

    app = CloudApp(object(), allowed_origin=None, secure_cookie=True)
    token = "A" * 43
    csrf = "b" * 43
    app.csrf({"HTTP_X_CSRF_TOKEN": csrf}, {"csrf_hash": token_hash(csrf)})
    assert app.cookie(token)[1].startswith("astra_session=" + token + ";")
    assert "; HttpOnly; SameSite=Lax; Secure" in app.cookie(token)[1]


@pytest.mark.parametrize("first,second", [
    ("2001:0db8:0000:0000:0000:0000:0000:0001", "2001:db8::1"),
    ("192.0.2.50", "::ffff:192.0.2.50"),
])
def test_auth_ip_rate_limit_canonicalizes_equivalent_peer_addresses(first, second):
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._auth_limiter = SlidingWindowRateLimiter(limit=100, window_seconds=900, max_keys=20)
    app._auth_ip_limiter = SlidingWindowRateLimiter(limit=1, window_seconds=900, max_keys=20)
    assert app.allow_auth({"REMOTE_ADDR": first}, "first@example.test") is True
    assert app.allow_auth({"REMOTE_ADDR": second}, "second@example.test") is False


def test_auth_ip_rate_limit_uses_one_fallback_bucket_for_invalid_peer_addresses():
    from security.rate_limiter import SlidingWindowRateLimiter

    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    app._auth_limiter = SlidingWindowRateLimiter(limit=100, window_seconds=900, max_keys=20)
    app._auth_ip_limiter = SlidingWindowRateLimiter(limit=1, window_seconds=900, max_keys=20)
    assert app.allow_auth({}, "first@example.test") is True
    assert app.allow_auth({"REMOTE_ADDR": "not-an-ip"}, "second@example.test") is False
    assert app.allow_auth({"REMOTE_ADDR": None}, "third@example.test") is False


@pytest.mark.parametrize("origin", [
    "http://astra.example",
    "https://localhost",
    "https://admin.local",
    "https://127.0.0.1",
    "https://10.0.0.8",
    "https://192.168.1.10",
    "https://169.254.1.1",
    "https://[::1]",
    "https://[fc00::1]",
    "https://astra.example:8443",
    "https://user@astra.example",
    "https://astra.example/path",
    "https://bad_host.example",
    "https://singlelabel",
    "https://astra.example?next=/panel",
])
def test_public_https_origin_rejects_non_public_or_malformed_destinations(origin):
    from api.cloud import is_public_https_origin
    assert is_public_https_origin(origin) is False


@pytest.mark.parametrize("origin", [
    "https://astra.example",
    "https://astra.example/",
    "https://shop.example.co.uk",
    "https://8.8.8.8",
    "https://[2606:4700:4700::1111]",
])
def test_public_https_origin_accepts_public_default_port_destinations(origin):
    from api.cloud import is_public_https_origin
    assert is_public_https_origin(origin) is True


@pytest.mark.parametrize("origin", [
    "https://astra.example..", "https://bad_label.astra.example",
    "https://-bad.astra.example", "https://bad-.astra.example",
    "https://astra.example.123", "https://astra..example",
    "https://localhost.localdomain", "https://db.localdomain",
])
def test_public_https_origin_rejects_malformed_dns_labels(origin):
    assert not is_public_https_origin(origin)


@pytest.mark.parametrize("origin", [
    "https://astra.example", "https://app.astra.example:443", "https://astra.example/",
])
def test_public_https_origin_accepts_valid_public_origins(origin):
    assert is_public_https_origin(origin)



def test_cloud_message_routes_require_session_and_csrf():
    csrf = "c" * 43
    token = "t" * 43
    user = {
        "id": "11111111-1111-4111-8111-111111111111",
        "tenant_id": "22222222-2222-4222-8222-222222222222",
        "email": "customer@example.test", "role": "customer",
        "csrf_hash": token_hash(csrf),
    }

    class MessageStore:
        def session_get(self, value):
            return user if value == token else None
        def list_messages(self, current_user, order_id):
            return [{"body": "hello"}] if order_id == "33333333-3333-4333-8333-333333333333" else None
        def create_message(self, current_user, order_id, body):
            return {"body": body}

    app = CloudApp(MessageStore(), allowed_origin="https://astra.example", secure_cookie=False)
    path = "/api/cloud/orders/33333333-3333-4333-8333-333333333333/messages"
    status = {}

    def start(value, headers):
        status["value"] = value

    base = {"PATH_INFO": path, "HTTP_COOKIE": "astra_session=" + token,
            "HTTP_ORIGIN": "https://astra.example", "REMOTE_ADDR": "192.0.2.1"}
    body = app({**base, "REQUEST_METHOD": "GET"}, start)[0]
    assert status["value"].startswith("200")
    assert json.loads(body)["messages"] == [{"body": "hello"}]

    hidden_path = "/api/cloud/orders/44444444-4444-4444-8444-444444444444/messages"
    body = app({**base, "PATH_INFO": hidden_path, "REQUEST_METHOD": "GET"}, start)[0]
    assert status["value"].startswith("404")
    assert json.loads(body)["error"] == "order_not_found"

    payload = json.dumps({"body": "new message"}).encode()
    body = app({**base, "REQUEST_METHOD": "POST", "HTTP_X_CSRF_TOKEN": csrf,
                "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(payload)),
                "wsgi.input": io.BytesIO(payload)}, start)[0]
    assert status["value"].startswith("201")
    assert json.loads(body)["message"]["body"] == "new message"

    body = app({**base, "REQUEST_METHOD": "POST", "CONTENT_TYPE": "application/json",
                "CONTENT_LENGTH": str(len(payload)), "wsgi.input": io.BytesIO(payload)}, start)[0]
    assert status["value"].startswith("403")
    assert json.loads(body)["error"] == "csrf_rejected"



def test_cloud_message_reads_apply_shared_per_user_rate_limit():
    token = "t" * 43
    user = {
        "id": "11111111-1111-4111-8111-111111111111",
        "tenant_id": "22222222-2222-4222-8222-222222222222",
        "email": "customer@example.test", "role": "customer",
        "csrf_hash": token_hash("c" * 43),
    }

    class LimitedMessageStore:
        def __init__(self):
            self.read_called = False
        def session_get(self, value):
            return user if value == token else None
        def allow_rate_limit(self, scope, subject, *, limit, window_seconds):
            assert scope == "messages_read"
            assert subject == hashlib.sha256(user["id"].encode("ascii")).hexdigest()
            assert limit == 120 and window_seconds == 60
            return False
        def list_messages(self, current_user, order_id):
            self.read_called = True
            return []

    store = LimitedMessageStore()
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    status = {}
    body = app({
        "PATH_INFO": "/api/cloud/orders/33333333-3333-4333-8333-333333333333/messages",
        "REQUEST_METHOD": "GET",
        "HTTP_COOKIE": "astra_session=" + token,
    }, lambda value, headers: status.update(value=value))[0]

    assert status["value"].startswith("429")
    assert json.loads(body)["error"] == "rate_limited"
    assert store.read_called is False


def test_cloud_message_store_rejects_invalid_body_and_order_id_before_database_access():
    store = object.__new__(CloudStore)
    user = {
        "id": "11111111-1111-4111-8111-111111111111",
        "tenant_id": "22222222-2222-4222-8222-222222222222",
        "role": "customer",
    }
    for invalid in (None, "", "   ", "x" * 4001, "nul\x00byte"):
        with pytest.raises(ValueError, match="invalid_message"):
            store.create_message(user, "33333333-3333-4333-8333-333333333333", invalid)
    assert store.list_messages(user, "not-a-uuid") is None
    with pytest.raises(LookupError, match="order_not_found"):
        store.create_message(user, "not-a-uuid", "valid message")



def test_cloud_auth_uses_shared_rate_limit_after_local_admission():
    class SharedStore:
        def __init__(self):
            self.calls = []
        def allow_rate_limit(self, scope, subject, *, limit, window_seconds):
            self.calls.append((scope, subject, limit, window_seconds))
            return scope != "auth_ip"

    store = SharedStore()
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    assert app.allow_auth({"REMOTE_ADDR": "192.0.2.10"}, "customer@example.test") is False
    assert len(store.calls) == 1
    assert store.calls[0][0] == "auth_ip"


def test_cloud_shared_rate_limit_failure_fails_closed():
    class BrokenSharedStore:
        def allow_rate_limit(self, *args, **kwargs):
            raise OSError("private database details")

    app = CloudApp(BrokenSharedStore(), allowed_origin=None, secure_cookie=False)
    assert app.allow_auth({"REMOTE_ADDR": "192.0.2.11"}, "customer@example.test") is False
    assert app.allow_public_lead({"REMOTE_ADDR": "192.0.2.11"}) is False


def test_cloud_store_rate_limit_validates_input_before_database_access():
    store = object.__new__(CloudStore)
    invalid = [
        ("bad scope", "subject", 1, 60),
        ("login", "", 1, 60),
        ("login", "subject", True, 60),
        ("login", "subject", 1, True),
        ("login", "subject", 1, 0),
    ]
    for scope, subject, limit, window in invalid:
        with pytest.raises(ValueError):
            store.allow_rate_limit(scope, subject, limit=limit, window_seconds=window)



def test_cloud_auth_and_public_leads_use_distinct_shared_budgets():
    class SharedStore:
        def __init__(self):
            self.calls = []
        def allow_rate_limit(self, scope, subject, *, limit, window_seconds):
            self.calls.append((scope, limit, window_seconds))
            return True

    store = SharedStore()
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    env = {"REMOTE_ADDR": "192.0.2.12"}
    assert app.allow_auth(env, "customer@example.test") is True
    assert app.allow_public_lead(env) is True
    assert store.calls == [
        ("auth_ip", 30, 900),
        ("auth_account", 10, 900),
        ("public_lead_ip", 10, 900),
    ]



def test_cloud_login_rotates_session_and_csrf_tokens_and_logout_revokes_only_one_session():
    from api.cloud import CloudApp, password_hash

    user_id = "11111111-1111-4111-8111-111111111111"
    tenant_id = "22222222-2222-4222-8222-222222222222"

    class SessionStore:
        def __init__(self):
            self.sessions = {}
            self.user = {
                "id": user_id, "tenant_id": tenant_id, "email": "customer@example.test",
                "role": "customer", "password_hash": password_hash("strong-password-123"),
            }
        def find_user(self, email):
            return self.user if email == self.user["email"] else None
        def session_create(self, token, csrf, current_user_id):
            assert current_user_id == user_id
            self.sessions[token] = {
                "id": user_id, "tenant_id": tenant_id, "email": self.user["email"],
                "role": "customer", "csrf_hash": token_hash(csrf),
            }
        def session_get(self, token):
            return self.sessions.get(token)
        def session_delete(self, token):
            self.sessions.pop(token, None)

    store = SessionStore()
    app = CloudApp(store, allowed_origin=None, secure_cookie=True)

    def call(path, method, *, payload=None, token=None, csrf=None):
        status, response_headers = {}, {}
        raw = json.dumps(payload or {}).encode()
        env = {
            "PATH_INFO": path, "REQUEST_METHOD": method,
            "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(raw)),
            "wsgi.input": io.BytesIO(raw),
        }
        if token:
            env["HTTP_COOKIE"] = "astra_session=" + token
        if csrf:
            env["HTTP_X_CSRF_TOKEN"] = csrf
        body = app(env, lambda value, headers: (status.update(value=value), response_headers.update(headers)))[0]
        return status["value"], response_headers, json.loads(body)

    login_payload = {"email": "customer@example.test", "password": "strong-password-123"}
    status1, headers1, body1 = call("/api/cloud/login", "POST", payload=login_payload)
    status2, headers2, body2 = call("/api/cloud/login", "POST", payload=login_payload)
    assert status1.startswith("200") and status2.startswith("200")
    token1 = next(value.split(";", 1)[0].split("=", 1)[1] for key, value in headers1.items() if key.lower() == "set-cookie")
    token2 = next(value.split(";", 1)[0].split("=", 1)[1] for key, value in headers2.items() if key.lower() == "set-cookie")
    assert token1 != token2
    assert body1["csrf"] != body2["csrf"]
    assert len(store.sessions) == 2

    status, headers, body = call(
        "/api/cloud/logout", "POST", token=token1, csrf=body1["csrf"]
    )
    assert status.startswith("200") and body == {"ok": True}
    cleared = next(value for key, value in headers.items() if key.lower() == "set-cookie")
    assert "Max-Age=0" in cleared and "Secure" in cleared
    assert token1 not in store.sessions and token2 in store.sessions

    status, _, body = call("/api/cloud/me", "GET", token=token1)
    assert status.startswith("401") and body["error"] == "authentication_required"
    status, _, body = call("/api/cloud/me", "GET", token=token2)
    assert status.startswith("200") and body["user"]["id"] == user_id


@pytest.mark.parametrize("raw", [
    b'{"name":"first","name":"second"}',
    b'{"outer":{"role":"customer","role":"admin"}}',
])
def test_cloud_json_body_rejects_duplicate_keys_at_any_depth(raw):
    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    with pytest.raises(ValueError, match="duplicate_json_key"):
        app.body({
            "CONTENT_LENGTH": str(len(raw)),
            "CONTENT_TYPE": "application/json",
            "wsgi.input": io.BytesIO(raw),
        })
