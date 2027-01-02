from __future__ import annotations
import base64, hashlib, hmac, ipaddress, json, os, re, secrets, time, uuid
from security.rate_limiter import SlidingWindowRateLimiter
from security.secrets import EnvironmentSecretProvider
from typing import Any
from urllib.parse import urlsplit, parse_qs

MAX_BODY = 32768
COOKIE = "astra_session"
EMAIL_RE = re.compile(r"^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,}$")

class CloudConfigError(RuntimeError): pass

def is_public_https_origin(value):
    """Validate a syntactic public HTTPS origin without performing DNS resolution."""
    if not isinstance(value, str) or not value or len(value) > 2048 or value != value.strip():
        return False
    try:
        parsed = urlsplit(value)
        port = parsed.port
        hostname = parsed.hostname
    except ValueError:
        return False
    if (parsed.scheme != "https" or not hostname or parsed.username is not None
            or parsed.password is not None or port not in (None, 443)
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        return False
    raw_host = hostname.lower()
    if raw_host.endswith(".."):
        return False
    host = raw_host[:-1] if raw_host.endswith(".") else raw_host
    if not host or len(host) > 253 or not host.isascii() or "%" in host:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if ":" in host or host in {"localhost", "localhost.localdomain", "local"} or host.endswith((
                ".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa")):
            return False
        labels = host.split(".")
        if len(labels) < 2:
            return False
        label_re = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
        if any(not label_re.fullmatch(label) for label in labels):
            return False
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63}", labels[-1]):
            return False
        return True
    return address.is_global


def valid_email(value):
    if not isinstance(value, str): raise ValueError("invalid_email")
    value = value.strip().lower()
    if len(value) > 254 or not EMAIL_RE.fullmatch(value): raise ValueError("invalid_email")
    return value

def password_hash(password):
    if not isinstance(password,str) or not 12 <= len(password) <= 256: raise ValueError("weak_password")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256",password.encode(),salt,310000)
    return "pbkdf2_sha256$310000$%s$%s" % (
        base64.urlsafe_b64encode(salt).decode().rstrip("="),
        base64.urlsafe_b64encode(digest).decode().rstrip("="))

_DUMMY_PASSWORD_HASH = "pbkdf2_sha256$310000$TzwqGQjX5vWks5KBcGFeTQ$sc2hufjuOSV4eMLWh04DGBiO-u7-lM54uR2R8Wu6nr4"


def password_verify(password, encoded):
    # Bound attacker-controlled work before running the deliberately expensive KDF.
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        return False
    try:
        algorithm, rounds, salt, digest = encoded.split("$")
        if algorithm != "pbkdf2_sha256" or int(rounds) != 310000: return False
        salt = base64.urlsafe_b64decode(salt + "=" * (-len(salt)%4))
        expected = base64.urlsafe_b64decode(digest + "=" * (-len(digest)%4))
        actual = hashlib.pbkdf2_hmac("sha256",password.encode(),salt,310000)
        return hmac.compare_digest(actual,expected)
    except (ValueError,TypeError,AttributeError): return False

def token_hash(token): return hashlib.sha256(token.encode("ascii")).hexdigest()

SCHEMA = """
CREATE TABLE IF NOT EXISTS cloud_tenants(id UUID PRIMARY KEY,name TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS cloud_users(id UUID PRIMARY KEY,tenant_id UUID NOT NULL REFERENCES cloud_tenants(id) ON DELETE CASCADE,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('customer','admin')),created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS cloud_sessions(token_hash CHAR(64) PRIMARY KEY,user_id UUID NOT NULL REFERENCES cloud_users(id) ON DELETE CASCADE,csrf_hash CHAR(64) NOT NULL,expires_at TIMESTAMPTZ NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS cloud_sessions_expiry_idx ON cloud_sessions(expires_at);
CREATE TABLE IF NOT EXISTS cloud_rate_limits(
 scope TEXT NOT NULL CHECK(scope ~ '^[a-z][a-z0-9_]{0,31}$'),
 subject_hash CHAR(64) NOT NULL,
 window_started_at TIMESTAMPTZ NOT NULL,
 hit_count INTEGER NOT NULL CHECK(hit_count>=1),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(scope,subject_hash)
);
CREATE INDEX IF NOT EXISTS cloud_rate_limits_updated_idx ON cloud_rate_limits(updated_at);
CREATE TABLE IF NOT EXISTS cloud_orders(id UUID PRIMARY KEY,tenant_id UUID NOT NULL REFERENCES cloud_tenants(id) ON DELETE CASCADE,customer_id UUID NOT NULL REFERENCES cloud_users(id) ON DELETE CASCADE,name TEXT NOT NULL,email TEXT NOT NULL,service TEXT NOT NULL,detail TEXT NOT NULL,style TEXT NOT NULL,description TEXT NOT NULL,requirements JSONB NOT NULL,complexity TEXT NOT NULL,estimate_min_minor BIGINT NOT NULL,estimate_max_minor BIGINT NOT NULL,status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','reviewed','proposal','won','lost')),created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS cloud_orders_tenant_created_idx ON cloud_orders(tenant_id,created_at DESC);
CREATE TABLE IF NOT EXISTS cloud_public_leads(
 id UUID PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL,service TEXT NOT NULL,detail TEXT NOT NULL,
 style TEXT NOT NULL,description TEXT NOT NULL,requirements JSONB NOT NULL,complexity TEXT NOT NULL,
 estimate_min_minor BIGINT NOT NULL,estimate_max_minor BIGINT NOT NULL,
 status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','reviewed','proposal','won','lost')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS cloud_public_leads_created_idx ON cloud_public_leads(created_at DESC);
CREATE TABLE IF NOT EXISTS cloud_messages(id UUID PRIMARY KEY,tenant_id UUID NOT NULL REFERENCES cloud_tenants(id) ON DELETE CASCADE,order_id UUID NOT NULL REFERENCES cloud_orders(id) ON DELETE CASCADE,author_id UUID NOT NULL REFERENCES cloud_users(id) ON DELETE CASCADE,body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 4000),created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS cloud_messages_thread_idx ON cloud_messages(order_id,created_at DESC,id DESC);
CREATE TABLE IF NOT EXISTS cloud_jobs(id UUID PRIMARY KEY,tenant_id UUID NOT NULL REFERENCES cloud_tenants(id) ON DELETE CASCADE,order_id UUID NOT NULL REFERENCES cloud_orders(id) ON DELETE CASCADE,job_type TEXT NOT NULL CHECK(job_type IN ('order_intake_review')),payload JSONB NOT NULL,status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','succeeded','failed')),attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0 AND attempts<=10),available_at TIMESTAMPTZ NOT NULL DEFAULT now(),lease_owner TEXT,lease_until TIMESTAMPTZ,result JSONB,last_error TEXT,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS cloud_jobs_claim_idx ON cloud_jobs(status,available_at,created_at);
CREATE INDEX IF NOT EXISTS cloud_jobs_order_idx ON cloud_jobs(order_id,created_at DESC); 
CREATE TABLE IF NOT EXISTS cloud_payment_requests(
 id UUID PRIMARY KEY, tenant_id UUID NOT NULL REFERENCES cloud_tenants(id) ON DELETE CASCADE,
 order_id UUID NOT NULL REFERENCES cloud_orders(id) ON DELETE CASCADE,
 amount_minor BIGINT NOT NULL CHECK(amount_minor BETWEEN 100 AND 100000000),
 currency CHAR(3) NOT NULL CHECK(currency='PLN'),
 stripe_session_id TEXT UNIQUE, paypal_order_id TEXT, provider TEXT NOT NULL DEFAULT 'paypal' CHECK(provider IN ('paypal','stripe_legacy')), checkout_url TEXT,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','succeeded','expired')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS cloud_payment_requests_order_idx ON cloud_payment_requests(order_id,created_at DESC);
CREATE TABLE IF NOT EXISTS cloud_payment_events(
 event_id TEXT PRIMARY KEY, payment_request_id UUID NOT NULL UNIQUE REFERENCES cloud_payment_requests(id),
 stripe_session_id TEXT UNIQUE, payment_intent_id TEXT UNIQUE, paypal_capture_id TEXT,
 amount_minor BIGINT NOT NULL CHECK(amount_minor>0), currency CHAR(3) NOT NULL CHECK(currency='PLN'),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE cloud_payment_requests ADD COLUMN IF NOT EXISTS provider TEXT NOT NULL DEFAULT 'paypal';
ALTER TABLE cloud_payment_requests ADD COLUMN IF NOT EXISTS paypal_order_id TEXT;
ALTER TABLE cloud_payment_events ALTER COLUMN stripe_session_id DROP NOT NULL;
ALTER TABLE cloud_payment_events ALTER COLUMN payment_intent_id DROP NOT NULL;
ALTER TABLE cloud_payment_events ADD COLUMN IF NOT EXISTS paypal_capture_id TEXT;
UPDATE cloud_payment_requests SET provider='stripe_legacy' WHERE stripe_session_id IS NOT NULL AND paypal_order_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS cloud_payment_events_paypal_capture_idx ON cloud_payment_events(paypal_capture_id) WHERE paypal_capture_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS cloud_payment_requests_paypal_order_idx ON cloud_payment_requests(paypal_order_id) WHERE paypal_order_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS cloud_finance_ledger(
 id UUID PRIMARY KEY, payment_request_id UUID NOT NULL UNIQUE REFERENCES cloud_payment_requests(id),
 kind TEXT NOT NULL CHECK(kind='income'), amount_minor BIGINT NOT NULL CHECK(amount_minor>0),
 currency CHAR(3) NOT NULL CHECK(currency='PLN'), category TEXT NOT NULL,
 occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

"""

class CloudStore:
    """PostgreSQL-only; deliberately has no SQLite or in-memory fallback."""
    def __init__(self,url):
        parsed=urlsplit(url)
        if parsed.scheme not in ("postgres","postgresql") or not parsed.hostname:
            raise CloudConfigError("DATABASE_URL must be PostgreSQL")
        if parsed.hostname not in {"localhost","127.0.0.1","::1"}:
            query=parse_qs(parsed.query,keep_blank_values=True)
            if "sslmode" not in query:
                # Render's private Postgres connection string omits sslmode.
                # Require TLS explicitly rather than weakening the remote-DB policy.
                separator="&" if parsed.query else "?"
                url=url+separator+"sslmode=require"
            elif query["sslmode"][0].lower() not in {"require","verify-ca","verify-full"}:
                raise CloudConfigError("Remote PostgreSQL requires sslmode=require or stronger")
        self.url=url
    def connect(self):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc: raise CloudConfigError("Install psycopg[binary]") from exc
        return psycopg.connect(self.url,row_factory=dict_row,connect_timeout=5)
    def initialize(self):
        with self.connect() as db:
            for statement in SCHEMA.split(";"):
                if statement.strip(): db.execute(statement)

    def allow_rate_limit(self, scope, subject, *, limit, window_seconds):
        """Apply a shared PostgreSQL fixed-window budget across all Cloud instances.

        Only a SHA-256 subject fingerprint is persisted. The upsert is atomic and
        clamps denied attempts at limit+1 so an attacker cannot overflow counters.
        A bounded stale-row cleanup keeps inactive identities from accumulating.
        """
        if not isinstance(scope, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", scope):
            raise ValueError("invalid_rate_limit_scope")
        if (not isinstance(subject, str) or not subject or len(subject) > 256
                or any(ord(char) < 32 for char in subject)):
            raise ValueError("invalid_rate_limit_subject")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100000:
            raise ValueError("invalid_rate_limit_limit")
        if (isinstance(window_seconds, bool) or not isinstance(window_seconds, int)
                or not 1 <= window_seconds <= 86400):
            raise ValueError("invalid_rate_limit_window")
        subject_hash = hashlib.sha256(subject.encode("utf-8")).hexdigest()
        with self.connect() as db:
            row = db.execute(
                """INSERT INTO cloud_rate_limits(scope,subject_hash,window_started_at,hit_count,updated_at)
                   VALUES(%s,%s,now(),1,now())
                   ON CONFLICT(scope,subject_hash) DO UPDATE SET
                     hit_count=CASE
                       WHEN cloud_rate_limits.window_started_at <= now() - (%s * interval '1 second') THEN 1
                       ELSE LEAST(cloud_rate_limits.hit_count + 1, %s + 1)
                     END,
                     window_started_at=CASE
                       WHEN cloud_rate_limits.window_started_at <= now() - (%s * interval '1 second') THEN now()
                       ELSE cloud_rate_limits.window_started_at
                     END,
                     updated_at=now()
                   RETURNING hit_count""",
                (scope, subject_hash, window_seconds, limit, window_seconds),
            ).fetchone()
            db.execute(
                """WITH stale AS (
                       SELECT scope,subject_hash FROM cloud_rate_limits
                       WHERE updated_at < now() - interval '1 day'
                       ORDER BY updated_at
                       FOR UPDATE SKIP LOCKED LIMIT 50
                   )
                   DELETE FROM cloud_rate_limits AS target USING stale
                   WHERE target.scope=stale.scope AND target.subject_hash=stale.subject_hash"""
            )
        return row is not None and int(row["hit_count"]) <= limit

    def bootstrap_admin(self,email,password):
        email=valid_email(email)
        if not isinstance(password,str) or len(password)<16: raise CloudConfigError("Admin password must contain at least 16 characters")
        with self.connect() as db:
            existing=db.execute("SELECT role,password_hash FROM cloud_users WHERE email=%s",(email,)).fetchone()
            if existing:
                if existing["role"] != "admin":
                    raise CloudConfigError("Configured administrator email already belongs to a non-admin account")
                if not password_verify(password,existing["password_hash"]):
                    raise CloudConfigError("Configured administrator password does not match the existing admin account")
                return
            tenant=uuid.uuid4(); user=uuid.uuid4()
            db.execute("INSERT INTO cloud_tenants(id,name) VALUES(%s,%s)",(tenant,"Astra Administration"))
            db.execute("INSERT INTO cloud_users(id,tenant_id,email,password_hash,role) VALUES(%s,%s,%s,%s,'admin')",(user,tenant,email,password_hash(password)))
    def register(self,email,password,name):
        email=valid_email(email)
        if not isinstance(name,str) or not name.strip() or len(name)>120: raise ValueError("invalid_name")
        hashed=password_hash(password); tenant=uuid.uuid4(); user=uuid.uuid4()
        with self.connect() as db:
            db.execute("INSERT INTO cloud_tenants(id,name) VALUES(%s,%s)",(tenant,name.strip()))
            db.execute("INSERT INTO cloud_users(id,tenant_id,email,password_hash,role) VALUES(%s,%s,%s,%s,'customer')",(user,tenant,email,hashed))
        return {"id":str(user),"tenant_id":str(tenant),"email":email,"role":"customer"}
    def find_user(self,email):
        with self.connect() as db: return db.execute("SELECT id,tenant_id,email,password_hash,role FROM cloud_users WHERE email=%s",(email,)).fetchone()
    def session_create(self,token,csrf,user_id):
        user_id=uuid.UUID(str(user_id))
        with self.connect() as db:
            db.execute("DELETE FROM cloud_sessions WHERE expires_at<=now()")
            db.execute("INSERT INTO cloud_sessions(token_hash,user_id,csrf_hash,expires_at) VALUES(%s,%s,%s,now()+interval '7 days')",(token_hash(token),user_id,token_hash(csrf)))
    def healthcheck(self):
        with self.connect() as db:
            db.execute("SELECT 1").fetchone()
        return True
    def session_get(self,token):
        with self.connect() as db: return db.execute("SELECT u.id,u.tenant_id,u.email,u.role,s.csrf_hash FROM cloud_sessions s JOIN cloud_users u ON u.id=s.user_id WHERE s.token_hash=%s AND s.expires_at>now()",(token_hash(token),)).fetchone()
    def session_delete(self,token):
        with self.connect() as db: db.execute("DELETE FROM cloud_sessions WHERE token_hash=%s",(token_hash(token),))
    def create_public_lead(self,payload,estimate):
        lead_id=uuid.uuid4()
        with self.connect() as db:
            db.execute("""INSERT INTO cloud_public_leads
                (id,name,email,service,detail,style,description,requirements,complexity,estimate_min_minor,estimate_max_minor)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)""",
                (lead_id,payload["name"],payload["email"],payload["service"],payload["detail"],payload["style"],
                 payload["description"],json.dumps(payload["requirements"]),payload["complexity"],estimate[0],estimate[1]))
        return str(lead_id)

    def list_public_leads(self,user):
        if user.get("role")!="admin": raise PermissionError("admin_required")
        with self.connect() as db:
            rows=db.execute("""SELECT id,name,email,service,detail,style,description,requirements,complexity,
                estimate_min_minor,estimate_max_minor,status,created_at
                FROM cloud_public_leads ORDER BY created_at DESC LIMIT 200""").fetchall()
        return [dict(row) for row in rows]

    def create_order(self,user,payload,estimate):
        oid=uuid.uuid4()
        with self.connect() as db:
            tenant_id=uuid.UUID(str(user["tenant_id"]))
            db.execute("""INSERT INTO cloud_orders(id,tenant_id,customer_id,name,email,service,detail,style,description,requirements,complexity,estimate_min_minor,estimate_max_minor)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)""",
            (oid,tenant_id,uuid.UUID(str(user["id"])),payload["name"],user["email"],payload["service"],payload["detail"],payload["style"],payload["description"],json.dumps(payload["requirements"]),payload["complexity"],estimate[0],estimate[1]))
            job_payload={"service":payload["service"],"detail":payload["detail"],"style":payload["style"],"description":payload["description"],"requirements":payload["requirements"],"complexity":payload["complexity"],"estimate_min_minor":estimate[0],"estimate_max_minor":estimate[1]}
            db.execute("INSERT INTO cloud_jobs(id,tenant_id,order_id,job_type,payload) VALUES(%s,%s,%s,'order_intake_review',%s::jsonb)",(uuid.uuid4(),tenant_id,oid,json.dumps(job_payload)))
        return str(oid)
    def list_orders(self,user):
        review_sql = """(SELECT result FROM cloud_jobs
            WHERE order_id=cloud_orders.id AND status='succeeded'
            ORDER BY updated_at DESC LIMIT 1) AS intake_review,
            (SELECT jsonb_build_object('amount_minor',amount_minor,'currency',currency,'status',status,'provider',provider,'checkout_url',checkout_url)
             FROM cloud_payment_requests WHERE order_id=cloud_orders.id ORDER BY created_at DESC LIMIT 1) AS payment"""
        with self.connect() as db:
            if user["role"]=="admin":
                rows=db.execute(f"SELECT id,tenant_id,customer_id,name,email,service,detail,style,description,requirements,complexity,estimate_min_minor,estimate_max_minor,status,created_at,{review_sql} FROM cloud_orders ORDER BY created_at DESC LIMIT 200").fetchall()
            else:
                rows=db.execute(f"SELECT id,name,email,service,detail,style,description,requirements,complexity,estimate_min_minor,estimate_max_minor,status,created_at,{review_sql} FROM cloud_orders WHERE tenant_id=%s AND customer_id=%s ORDER BY created_at DESC LIMIT 100",(uuid.UUID(str(user["tenant_id"])),uuid.UUID(str(user["id"])))).fetchall()
        return [dict(row) for row in rows]

    def list_messages(self, user, order_id):
        """List a thread only when the caller can access its parent order.

        Return None for an inaccessible/missing order so callers can use one
        non-enumerating 404 response for both cases.
        """
        try:
            oid = uuid.UUID(str(order_id))
            user_id = uuid.UUID(str(user["id"]))
            tenant_id = uuid.UUID(str(user["tenant_id"]))
        except (ValueError, KeyError, TypeError, AttributeError):
            return None
        with self.connect() as db:
            if user.get("role") == "admin":
                order = db.execute(
                    "SELECT id FROM cloud_orders WHERE id=%s", (oid,)
                ).fetchone()
            else:
                order = db.execute(
                    "SELECT id FROM cloud_orders WHERE id=%s AND tenant_id=%s AND customer_id=%s",
                    (oid, tenant_id, user_id),
                ).fetchone()
            if order is None:
                return None
            rows = db.execute(
                """SELECT id,order_id,author_id,body,created_at
                   FROM cloud_messages WHERE order_id=%s
                   ORDER BY created_at DESC,id DESC LIMIT 100""",
                (oid,),
            ).fetchall()
        # Fetch newest messages under the bounded query, then render oldest-first.
        return [dict(row) for row in reversed(rows)]

    def create_message(self, user, order_id, body):
        """Append a bounded message after checking access to the parent order."""
        if not isinstance(body, str):
            raise ValueError("invalid_message")
        clean_body = body.strip()
        if not 1 <= len(clean_body) <= 4000 or "\x00" in clean_body:
            raise ValueError("invalid_message")
        try:
            oid = uuid.UUID(str(order_id))
            user_id = uuid.UUID(str(user["id"]))
            tenant_id = uuid.UUID(str(user["tenant_id"]))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise LookupError("order_not_found") from None
        with self.connect() as db:
            if user.get("role") == "admin":
                order = db.execute(
                    "SELECT id,tenant_id FROM cloud_orders WHERE id=%s FOR UPDATE", (oid,)
                ).fetchone()
            else:
                order = db.execute(
                    """SELECT id,tenant_id FROM cloud_orders
                       WHERE id=%s AND tenant_id=%s AND customer_id=%s FOR UPDATE""",
                    (oid, tenant_id, user_id),
                ).fetchone()
            if order is None:
                raise LookupError("order_not_found")
            row = db.execute(
                """INSERT INTO cloud_messages(id,tenant_id,order_id,author_id,body)
                   VALUES(%s,%s,%s,%s,%s)
                   RETURNING id,order_id,author_id,body,created_at""",
                (uuid.uuid4(), order["tenant_id"], oid, user_id, clean_body),
            ).fetchone()
        return dict(row)

    def create_payment_request(self, user, order_id, amount_minor):

        if user.get("role") != "admin": raise PermissionError("admin_required")
        if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or not 100 <= amount_minor <= 100_000_000:
            raise ValueError("invalid_payment_amount")
        oid=uuid.UUID(str(order_id))
        with self.connect() as db:
            order=db.execute("SELECT id,tenant_id,email,service,status FROM cloud_orders WHERE id=%s FOR UPDATE",(oid,)).fetchone()
            if not order: raise LookupError("order_not_found")
            if order["status"] != "proposal": raise ValueError("order_must_be_proposal")
            existing=db.execute("SELECT id,amount_minor,currency,stripe_session_id,paypal_order_id,provider,checkout_url,status FROM cloud_payment_requests WHERE order_id=%s AND status='pending' ORDER BY created_at DESC LIMIT 1",(oid,)).fetchone()
            if existing:
                if int(existing["amount_minor"]) != amount_minor: raise ValueError("pending_payment_request_exists")
                if existing.get("provider") != "paypal": raise ValueError("pending_payment_provider_mismatch")
                return {**dict(existing),"id":str(existing["id"]),"order_id":str(oid),"email":order["email"],"service":order["service"]}
            payment_id=uuid.uuid4()
            db.execute("INSERT INTO cloud_payment_requests(id,tenant_id,order_id,amount_minor,currency,provider) VALUES(%s,%s,%s,%s,'PLN','paypal')",(payment_id,order["tenant_id"],oid,amount_minor))
        return {"id":str(payment_id),"order_id":str(oid),"amount_minor":amount_minor,"currency":"PLN","provider":"paypal","stripe_session_id":None,"paypal_order_id":None,"checkout_url":None,"status":"pending","email":order["email"],"service":order["service"]}

    def attach_checkout_session(self, payment_request_id, session_id, checkout_url):
        try:
            parsed = urlsplit(checkout_url) if isinstance(checkout_url, str) else None
            port = parsed.port if parsed is not None else None
        except ValueError as exc:
            raise ValueError("invalid_checkout_session") from exc
        if (not isinstance(session_id, str) or not re.fullmatch(r"cs_[A-Za-z0-9_]{8,128}", session_id)
                or parsed is None or parsed.scheme != "https" or parsed.hostname != "checkout.stripe.com"
                or parsed.username or parsed.password or port not in (None, 443)
                or parsed.fragment or parsed.query
                or not parsed.path.rstrip("/").endswith("/" + session_id)):
            raise ValueError("invalid_checkout_session")
        with self.connect() as db:
            row=db.execute("UPDATE cloud_payment_requests SET stripe_session_id=%s,provider='stripe_legacy',checkout_url=%s,updated_at=now() WHERE id=%s AND status='pending' AND paypal_order_id IS NULL AND (stripe_session_id IS NULL OR stripe_session_id=%s) RETURNING id",(session_id,checkout_url,uuid.UUID(str(payment_request_id)),session_id)).fetchone()
        if not row: raise ValueError("payment_request_not_attachable")
        return True

    def get_paypal_capture_request(self, user, order_id, paypal_order_id):
        if not isinstance(paypal_order_id,str) or not re.fullmatch(r"[A-Z0-9]{10,32}",paypal_order_id):
            raise ValueError("invalid_paypal_order")
        oid=uuid.UUID(str(order_id))
        with self.connect() as db:
            if user.get("role")=="admin":
                row=db.execute("SELECT p.id,p.order_id,p.amount_minor,p.currency,p.paypal_order_id,p.status FROM cloud_payment_requests p WHERE p.order_id=%s AND p.paypal_order_id=%s AND p.provider='paypal' ORDER BY p.created_at DESC LIMIT 1",(oid,paypal_order_id)).fetchone()
            else:
                row=db.execute("SELECT p.id,p.order_id,p.amount_minor,p.currency,p.paypal_order_id,p.status FROM cloud_payment_requests p JOIN cloud_orders o ON o.id=p.order_id WHERE p.order_id=%s AND p.paypal_order_id=%s AND p.provider='paypal' AND o.tenant_id=%s AND o.customer_id=%s ORDER BY p.created_at DESC LIMIT 1",(oid,paypal_order_id,uuid.UUID(str(user["tenant_id"])),uuid.UUID(str(user["id"])))).fetchone()
        return dict(row) if row else None

    def attach_paypal_order(self, payment_request_id, order_id, approval_url):
        try:
            parsed = urlsplit(approval_url) if isinstance(approval_url, str) else None
            port = parsed.port if parsed is not None else None
        except ValueError as exc:
            raise ValueError("invalid_paypal_order") from exc
        if (not isinstance(order_id,str) or not re.fullmatch(r"[A-Z0-9]{10,32}",order_id)
                or parsed is None or parsed.scheme!="https" or parsed.hostname not in {"www.sandbox.paypal.com","www.paypal.com"}
                or parsed.path not in {"/checkoutnow","/checkoutnow/"} or parsed.username or parsed.password
                or port not in (None,443) or parsed.fragment):
            raise ValueError("invalid_paypal_order")
        with self.connect() as db:
            row=db.execute("UPDATE cloud_payment_requests SET paypal_order_id=%s,checkout_url=%s,updated_at=now() WHERE id=%s AND provider='paypal' AND status='pending' AND (paypal_order_id IS NULL OR paypal_order_id=%s) RETURNING id",(order_id,approval_url,uuid.UUID(str(payment_request_id)),order_id)).fetchone()
        if not row: raise ValueError("payment_request_not_attachable")
        return True

    def complete_paypal_capture(self, payment):
        if not isinstance(payment,dict) or not isinstance(payment.get("event_id"),str) or not 1<=len(payment["event_id"])<=255:
            raise ValueError("invalid_payment_event")
        if (not isinstance(payment.get("capture_id"),str) or not re.fullmatch(r"[A-Z0-9]{8,32}",payment["capture_id"])
                or not isinstance(payment.get("paypal_order_id"),str) or not re.fullmatch(r"[A-Z0-9]{10,32}",payment["paypal_order_id"])
                or isinstance(payment.get("amount_minor"),bool) or not isinstance(payment.get("amount_minor"),int)
                or not 100<=payment["amount_minor"]<=100000000 or payment.get("currency")!="PLN"):
            raise ValueError("invalid_payment_details")
        payment_request_id=payment.get("payment_request_id")
        if payment_request_id is not None and (not isinstance(payment_request_id,str) or not re.fullmatch(r"[0-9a-f-]{36}",payment_request_id)):
            raise ValueError("invalid_payment_request_reference")
        with self.connect() as db:
            request=db.execute("SELECT id,order_id,amount_minor,currency,paypal_order_id,provider,status FROM cloud_payment_requests WHERE paypal_order_id=%s AND provider='paypal' FOR UPDATE",(payment["paypal_order_id"],)).fetchone()
            if not request: raise ValueError("payment_request_not_found")
            if (payment_request_id is not None and str(request["id"]) != payment_request_id
                    or request["provider"]!="paypal"
                    or int(request["amount_minor"]) != payment["amount_minor"]
                    or request["currency"] != payment["currency"]
                    or request["paypal_order_id"] != payment["paypal_order_id"]):
                raise ValueError("payment_details_mismatch")
            if request["status"] == "succeeded":
                settled = db.execute(
                    "SELECT paypal_capture_id,amount_minor,currency FROM cloud_payment_events WHERE payment_request_id=%s",
                    (request["id"],),
                ).fetchone()
                if (not settled or settled["paypal_capture_id"] != payment["capture_id"]
                        or int(settled["amount_minor"]) != payment["amount_minor"]
                        or settled["currency"] != payment["currency"]):
                    raise ValueError("payment_already_settled_with_different_capture")
                return {"recorded":False,"duplicate":True}
            if request["status"] != "pending": raise ValueError("payment_request_not_pending")
            db.execute("INSERT INTO cloud_payment_events(event_id,payment_request_id,paypal_capture_id,amount_minor,currency) VALUES(%s,%s,%s,%s,'PLN')",(payment["event_id"],request["id"],payment["capture_id"],payment["amount_minor"]))
            db.execute("INSERT INTO cloud_finance_ledger(id,payment_request_id,kind,amount_minor,currency,category) VALUES(%s,%s,'income',%s,'PLN','paypal_capture_settled')",(uuid.uuid4(),request["id"],payment["amount_minor"]))
            db.execute("UPDATE cloud_payment_requests SET status='succeeded',updated_at=now() WHERE id=%s",(request["id"],))
            db.execute("UPDATE cloud_orders SET status='won' WHERE id=%s",(request["order_id"],))
        return {"recorded":True,"duplicate":False,"amount_minor":payment["amount_minor"],"currency":"PLN"}

    def complete_stripe_checkout(self, payment):
        with self.connect() as db:
            request=db.execute("SELECT id,order_id,amount_minor,currency,stripe_session_id,status,provider FROM cloud_payment_requests WHERE id=%s FOR UPDATE",(uuid.UUID(str(payment["payment_request_id"])),)).fetchone()
            if not request: raise ValueError("payment_request_not_found")
            if request["provider"] != "stripe_legacy" or str(request["order_id"]) != payment["order_id"] or int(request["amount_minor"]) != payment["amount_minor"] or request["currency"] != payment["currency"] or request["stripe_session_id"] != payment["session_id"]:
                raise ValueError("payment_details_mismatch")
            if request["status"] == "succeeded":
                settled = db.execute(
                    "SELECT stripe_session_id,payment_intent_id,amount_minor,currency FROM cloud_payment_events WHERE payment_request_id=%s",
                    (request["id"],),
                ).fetchone()
                if (not settled or settled["stripe_session_id"] != payment["session_id"]
                        or settled["payment_intent_id"] != payment["payment_intent_id"]
                        or int(settled["amount_minor"]) != payment["amount_minor"]
                        or settled["currency"] != payment["currency"]):
                    raise ValueError("payment_already_settled_with_different_checkout")
                return {"recorded":False,"duplicate":True}
            if request["status"] != "pending": raise ValueError("payment_request_not_pending")
            db.execute("INSERT INTO cloud_payment_events(event_id,payment_request_id,stripe_session_id,payment_intent_id,amount_minor,currency) VALUES(%s,%s,%s,%s,%s,'PLN')",(payment["event_id"],request["id"],payment["session_id"],payment["payment_intent_id"],payment["amount_minor"]))
            db.execute("INSERT INTO cloud_finance_ledger(id,payment_request_id,kind,amount_minor,currency,category) VALUES(%s,%s,'income',%s,'PLN','stripe_checkout_settled')",(uuid.uuid4(),request["id"],payment["amount_minor"]))
            db.execute("UPDATE cloud_payment_requests SET status='succeeded',updated_at=now() WHERE id=%s",(request["id"],))
            db.execute("UPDATE cloud_orders SET status='won' WHERE id=%s",(request["order_id"],))
        return {"recorded":True,"duplicate":False,"amount_minor":payment["amount_minor"],"currency":"PLN"}

    def claim_job(self,worker_id,lease_seconds=300,order_id=None):
        if not isinstance(worker_id,str) or not worker_id or len(worker_id)>120: raise ValueError("invalid_worker_id")
        lease_seconds=max(30,min(900,int(lease_seconds)))
        target_order=uuid.UUID(str(order_id)) if order_id is not None else None
        lease_token=uuid.uuid4().hex
        with self.connect() as db:
            row=db.execute("""WITH candidate AS (
                SELECT id FROM cloud_jobs
                WHERE status='queued' AND available_at<=now() AND (%s::uuid IS NULL OR order_id=%s)
                ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1
            )
            UPDATE cloud_jobs AS j SET status='running',attempts=j.attempts+1,
                lease_owner=%s,lease_until=now()+(%s * interval '1 second'),updated_at=now()
            FROM candidate WHERE j.id=candidate.id
            RETURNING j.id,j.tenant_id,j.order_id,j.job_type,j.payload,j.attempts,j.lease_owner""",(target_order,target_order,lease_token,lease_seconds)).fetchone()
        return dict(row) if row else None

    def recover_expired_jobs(self):
        with self.connect() as db:
            rows=db.execute("""UPDATE cloud_jobs SET status=CASE WHEN attempts>=5 THEN 'failed' ELSE 'queued' END,
                available_at=now()+interval '30 seconds',lease_owner=NULL,lease_until=NULL,
                last_error='worker_lease_expired',updated_at=now()
                WHERE status='running' AND lease_until<now() RETURNING id""").fetchall()
        return len(rows)

    def complete_job(self,job_id,worker_id,result):
        if not isinstance(result,dict): raise ValueError("job_result_must_be_object")
        encoded=json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)
        if len(encoded.encode("utf-8"))>65536: raise ValueError("job_result_too_large")
        with self.connect() as db:
            row=db.execute("""UPDATE cloud_jobs SET status='succeeded',result=%s::jsonb,
                lease_owner=NULL,lease_until=NULL,last_error=NULL,updated_at=now()
                WHERE id=%s AND status='running' AND lease_owner=%s AND lease_until>now() RETURNING order_id""",
                (encoded,uuid.UUID(str(job_id)),worker_id)).fetchone()
            if row:
                db.execute("UPDATE cloud_orders SET status='reviewed' WHERE id=%s AND status='new'",(row["order_id"],))
        return row is not None

    def fail_job(self,job_id,worker_id,error):
        safe_error=re.sub(r"[^a-zA-Z0-9_.:-]","_",str(error))[:120] or "worker_error"
        with self.connect() as db:
            row=db.execute("""UPDATE cloud_jobs SET status=CASE WHEN attempts>=5 THEN 'failed' ELSE 'queued' END,
                available_at=now()+((LEAST(300,POWER(2,attempts)::int)) * interval '1 second'),
                lease_owner=NULL,lease_until=NULL,last_error=%s,updated_at=now()
                WHERE id=%s AND status='running' AND lease_owner=%s AND lease_until>now() RETURNING id""",
                (safe_error,uuid.UUID(str(job_id)),worker_id)).fetchone()
        return row is not None

    def update_status(self,user,order_id,status):
        if user.get("role") != "admin": return False
        if not isinstance(status, str) or status not in {"new","reviewed","proposal","won","lost"}:
            raise ValueError("invalid_status")
        transitions = {
            "new": {"reviewed", "lost"},
            "reviewed": {"proposal", "lost"},
            "proposal": {"won", "lost"},
            "won": set(),
            "lost": set(),
        }
        oid = uuid.UUID(str(order_id))
        with self.connect() as db:
            row = db.execute(
                "SELECT status FROM cloud_orders WHERE id=%s FOR UPDATE", (oid,)
            ).fetchone()
            if row is None:
                return False
            current = row["status"]
            if status == current:
                return True
            if status not in transitions.get(current, set()):
                raise ValueError("invalid_status_transition")
            changed = db.execute(
                "UPDATE cloud_orders SET status=%s WHERE id=%s AND status=%s RETURNING id",
                (status, oid, current),
            ).fetchone()
        return changed is not None

class CloudApp:
    def __init__(self,store,*,allowed_origin,secure_cookie=True,registration_enabled=False):
        self.store=store; self.origin=allowed_origin.rstrip("/") if allowed_origin else None; self.secure=secure_cookie
        self.registration_enabled=registration_enabled
        self._auth_limiter=SlidingWindowRateLimiter(limit=10,window_seconds=900,max_keys=4096)
        self._auth_ip_limiter=SlidingWindowRateLimiter(limit=30,window_seconds=900,max_keys=4096)
        # Public lead intake is limited per source IP, not through the shared
        # synthetic "public-lead" account bucket (which throttled every visitor).
        self._public_lead_ip_limiter=SlidingWindowRateLimiter(limit=10,window_seconds=900,max_keys=4096)
        self._message_read_limiter=SlidingWindowRateLimiter(limit=120,window_seconds=60,max_keys=4096)
    def response(self,start,status,data,headers=()):
        body=json.dumps(data,ensure_ascii=False,separators=(",",":"),default=str).encode()
        base=[("Content-Type","application/json; charset=utf-8"),("Content-Length",str(len(body))),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("Referrer-Policy","no-referrer"),("X-Frame-Options","DENY"),("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'"),("Vary","Cookie, Origin")]
        if self.origin: base.extend([("Access-Control-Allow-Origin",self.origin),("Access-Control-Allow-Credentials","true"),("Access-Control-Allow-Headers","Content-Type, X-CSRF-Token"),("Access-Control-Allow-Methods","GET, POST, PATCH, OPTIONS")])
        start(status,base+list(headers)); return [body]
    def cookie(self,token,clear=False):
        value=f"{COOKIE}={'' if clear else token}; Path=/; Max-Age={0 if clear else 604800}; HttpOnly; SameSite=Lax"
        if self.secure: value+="; Secure"
        return ("Set-Cookie",value)
    def body(self,env):
        try: size=int(env.get("CONTENT_LENGTH") or "0")
        except ValueError: raise ValueError("bad_length")
        if size<0 or size>MAX_BODY: raise ValueError("body_too_large")
        raw=env["wsgi.input"].read(size)
        if len(raw)!=size: raise ValueError("truncated_body")
        if not raw: return {}
        if env.get("CONTENT_TYPE","").split(";",1)[0].strip().lower()!="application/json": raise ValueError("json_required")
        def unique_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate_json_key")
                result[key] = value
            return result
        data=json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(data,dict): raise ValueError("object_required")
        return data
    def user(self,env):
        token=None
        for item in env.get("HTTP_COOKIE","").split(";"):
            key,sep,val=item.strip().partition("=")
            if sep and key==COOKIE: token=val
        # Session tokens are 32 random bytes encoded as unpadded base64url.
        # Reject malformed cookie input before hashing or touching the database.
        if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",token): return None,None
        row=self.store.session_get(token)
        return (row,token) if row else (None,None)
    def csrf(self,env,user):
        value=env.get("HTTP_X_CSRF_TOKEN","")
        # Keep malformed/untrusted header values on the normal auth-failure path;
        # token_hash() intentionally accepts only ASCII input.
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",value):
            raise PermissionError("csrf")
        if not hmac.compare_digest(token_hash(value),user["csrf_hash"]):
            raise PermissionError("csrf")
    @staticmethod
    def _peer_ip_key(env):
        remote=env.get("REMOTE_ADDR")
        try:
            address=ipaddress.ip_address(remote) if isinstance(remote,str) else None
            # Treat IPv4-mapped IPv6 peers as the same source as native IPv4.
            if isinstance(address,ipaddress.IPv6Address) and address.ipv4_mapped:
                address=address.ipv4_mapped
            normalized=address.compressed if address is not None else "unknown"
        except ValueError:
            normalized="unknown"
        return hashlib.sha256(normalized.encode("ascii")).hexdigest()
    def _shared_rate_limit(self, scope, subject, *, limit, window_seconds):
        shared = getattr(self.store, "allow_rate_limit", None)
        if not callable(shared):
            # Lightweight test doubles and local-only adapters retain the
            # bounded in-process limiter; the production CloudStore is shared.
            return True
        try:
            return bool(shared(scope, subject, limit=limit, window_seconds=window_seconds))
        except Exception:
            # A database failure must not silently disable abuse protection.
            return False

    def allow_auth(self,env,email):
        account_key=hashlib.sha256(str(email).strip().casefold().encode("utf-8","replace")).hexdigest()
        ip_key=self._peer_ip_key(env)
        # Apply independent account and source-IP budgets. A composite-only
        # key lets an attacker bypass throttling by rotating email addresses.
        # Check the source-IP budget first. Once an IP is blocked, do not
        # allocate account buckets for attacker-controlled rotating identities.
        ip_allowed=(self._auth_ip_limiter.allow(ip_key).allowed
                    and self._shared_rate_limit("auth_ip", ip_key, limit=30, window_seconds=900))
        if not ip_allowed:
            return False
        return (self._auth_limiter.allow(account_key).allowed
                and self._shared_rate_limit("auth_account", account_key, limit=10, window_seconds=900))
    def allow_public_lead(self,env):
        # Use the same canonical peer identity as login/registration throttling.
        # WSGI REMOTE_ADDR is the peer address, never an untrusted forwarded header.
        key = self._peer_ip_key(env)
        return (self._public_lead_ip_limiter.allow(key).allowed
                and self._shared_rate_limit("public_lead_ip", key, limit=10, window_seconds=900))
    def allow_message_read(self,user):
        # Thread reads are bounded per authenticated identity and shared across
        # Cloud instances; a database outage fails closed through _shared_rate_limit.
        try:
            key=hashlib.sha256(str(user["id"]).encode("ascii")).hexdigest()
        except (KeyError,UnicodeEncodeError,TypeError):
            return False
        return (self._message_read_limiter.allow(key).allowed
                and self._shared_rate_limit("messages_read",key,limit=120,window_seconds=60))
    def raw_body(self,env):
        try: size=int(env.get("CONTENT_LENGTH") or "0")
        except ValueError: raise ValueError("bad_length")
        if size<1 or size>65536: raise ValueError("body_too_large")
        raw=env["wsgi.input"].read(size)
        if len(raw)!=size: raise ValueError("truncated_body")
        return raw

    def __call__(self,env,start):
        method=env.get("REQUEST_METHOD","GET").upper(); path=env.get("PATH_INFO","/")
        if path=="/healthz" and method=="GET":
            try:
                self.store.healthcheck()
            except Exception:
                return self.response(start,"503 Service Unavailable",{"status":"unavailable","service":"astra-cloud"})
            return self.response(start,"200 OK",{"status":"ok","service":"astra-cloud"})
        if path == "/api/orders": path = "/api/cloud/orders"
        if not path.startswith("/api/cloud/"): return self.response(start,"404 Not Found",{"error":"not_found"})
        if path == "/api/cloud/paypal/webhook":
            if method != "POST": return self.response(start,"405 Method Not Allowed",{"error":"method_not_allowed"})
            required=("PAYPAL_CLIENT_ID","PAYPAL_CLIENT_SECRET","PAYPAL_WEBHOOK_ID")
            try:
                secret_provider = EnvironmentSecretProvider()
                missing = any(not secret_provider.get(key) for key in required)
            except ValueError:
                missing = True
            if missing:
                return self.response(start,"503 Service Unavailable",{"error":"payments_not_configured"})
            try:
                from api.paypal_gateway import PayPalGatewayError, PayPalWebhookVerificationError, verify_webhook_event, settled_capture
                raw=self.raw_body(env)
                event=json.loads(raw.decode("utf-8"))
                headers={
                    "PAYPAL-TRANSMISSION-ID":env.get("HTTP_PAYPAL_TRANSMISSION_ID",""),
                    "PAYPAL-TRANSMISSION-TIME":env.get("HTTP_PAYPAL_TRANSMISSION_TIME",""),
                    "PAYPAL-TRANSMISSION-SIG":env.get("HTTP_PAYPAL_TRANSMISSION_SIG",""),
                    "PAYPAL-CERT-URL":env.get("HTTP_PAYPAL_CERT_URL",""),
                    "PAYPAL-AUTH-ALGO":env.get("HTTP_PAYPAL_AUTH_ALGO",""),
                }
                verify_webhook_event(event,headers)
                payment=settled_capture(event)
                if payment is not None: self.store.complete_paypal_capture(payment)
                return self.response(start,"200 OK",{"received":True})
            except (PayPalWebhookVerificationError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
                return self.response(start,"400 Bad Request",{"error":"invalid_payment_event"})
            except PayPalGatewayError:
                return self.response(start,"503 Service Unavailable",{"error":"payment_event_temporarily_unavailable"})
            except Exception:
                return self.response(start,"503 Service Unavailable",{"error":"payment_event_temporarily_unavailable"})
        if path == "/api/cloud/stripe/webhook":
            if method != "POST": return self.response(start,"405 Method Not Allowed",{"error":"method_not_allowed"})
            try:
                webhook_secret=EnvironmentSecretProvider().get("STRIPE_WEBHOOK_SECRET") or ""
            except ValueError:
                webhook_secret=""
            if not webhook_secret: return self.response(start,"503 Service Unavailable",{"error":"payments_not_configured"})
            try:
                from api.stripe_gateway import StripeGatewayError, verify_webhook_signature, settled_checkout
                raw=self.raw_body(env)
                event=verify_webhook_signature(raw,env.get("HTTP_STRIPE_SIGNATURE",""),webhook_secret)
                payment=settled_checkout(event)
                if payment is not None: self.store.complete_stripe_checkout(payment)
                return self.response(start,"200 OK",{"received":True})
            except (StripeGatewayError, ValueError):
                return self.response(start,"400 Bad Request",{"error":"invalid_payment_event"})
            except Exception:
                return self.response(start,"503 Service Unavailable",{"error":"payment_event_temporarily_unavailable"})
        origin=env.get("HTTP_ORIGIN")
        if origin and (not self.origin or origin.rstrip("/")!=self.origin or not origin.startswith("https://")):
            return self.response(start,"403 Forbidden",{"error":"origin_rejected"})
        if method=="OPTIONS": return self.response(start,"200 OK",{"ok":True})
        try:
            data=self.body(env) if method in {"POST","PATCH"} else {}
            if path=="/api/cloud/register" and method=="POST":
                if not self.registration_enabled: return self.response(start,"503 Service Unavailable",{"error":"registration_disabled"})
                if data.get("consent") is not True: raise ValueError("registration_consent_required")
                email=valid_email(data.get("email"))
                if not self.allow_auth(env,email): return self.response(start,"429 Too Many Requests",{"error":"rate_limited"})
                user=self.store.register(email,data.get("password"),data.get("name"))
                return self.response(start,"201 Created",{"user":user})
            if path=="/api/cloud/login" and method=="POST":
                email=valid_email(data.get("email"))
                if not self.allow_auth(env,email): return self.response(start,"429 Too Many Requests",{"error":"rate_limited"})
                row=self.store.find_user(email)
                encoded = row["password_hash"] if row else _DUMMY_PASSWORD_HASH
                password_ok = password_verify(data.get("password"), encoded)
                if row is None or not password_ok:
                    return self.response(start,"401 Unauthorized",{"error":"invalid_credentials"})
                token=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
                csrf=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
                self.store.session_create(token,csrf,str(row["id"]))
                user={"id":str(row["id"]),"tenant_id":str(row["tenant_id"]),"email":row["email"],"role":row["role"]}
                return self.response(start,"200 OK",{"user":user,"csrf":csrf},[self.cookie(token)])
            if path=="/api/cloud/public-leads":
                if method!="POST": return self.response(start,"405 Method Not Allowed",{"error":"method_not_allowed"})
                if not self.origin or origin!=self.origin:
                    return self.response(start,"403 Forbidden",{"error":"origin_rejected"})
                if not self.allow_public_lead(env):
                    return self.response(start,"429 Too Many Requests",{"error":"rate_limited"})
                from api.order_intake import validate_order
                from business.pricing import estimate_project
                clean=validate_order(data)
                estimate=estimate_project(clean["service"],clean["detail"],clean["complexity"])
                lead_id=self.store.create_public_lead(clean,(estimate.min_minor,estimate.max_minor))
                return self.response(start,"201 Created",{
                    "id":lead_id,"status":"received",
                    "message":"Zapytanie zostało zapisane. Skontaktujemy się po sprawdzeniu zakresu.",
                    "estimate":{"min_pln":estimate.min_minor/100,"max_pln":estimate.max_minor/100}
                })
            user,token=self.user(env)
            if path=="/api/cloud/logout" and method=="POST":
                if user: self.csrf(env,user); self.store.session_delete(token)
                return self.response(start,"200 OK",{"ok":True},[self.cookie("",True)])
            if not user: return self.response(start,"401 Unauthorized",{"error":"authentication_required"})
            if method in {"POST","PATCH"}: self.csrf(env,user)
            if path=="/api/cloud/me" and method=="GET":
                return self.response(start,"200 OK",{"user":{k:str(user[k]) if k in {"id","tenant_id"} else user[k] for k in ("id","tenant_id","email","role")}})
            if path=="/api/cloud/leads" and method=="GET":
                if user["role"]!="admin": return self.response(start,"403 Forbidden",{"error":"admin_required"})
                return self.response(start,"200 OK",{"leads":self.store.list_public_leads(user)})
            if path=="/api/cloud/orders" and method=="GET": return self.response(start,"200 OK",{"orders":self.store.list_orders(user)})
            if path=="/api/cloud/orders" and method=="POST":
                if not self.allow_auth(env,"order:"+str(user["id"])):
                    return self.response(start,"429 Too Many Requests",{"error":"rate_limited"})
                from api.order_intake import validate_order
                from business.pricing import estimate_project
                clean=validate_order(data)
                if clean["email"] != user["email"]: return self.response(start,"400 Bad Request",{"error":"email_must_match_account"})
                estimate=estimate_project(clean["service"],clean["detail"],clean["complexity"])
                oid=self.store.create_order(user,clean,(estimate.min_minor,estimate.max_minor))
                from api.cloud_worker import process_pending_job
                reviewed=process_pending_job(self.store,"request-"+uuid.uuid4().hex,oid)
                status="reviewed" if reviewed else "new"
                message="Zapytanie zapisano i wykonano wstępną analizę." if reviewed else "Zapytanie zapisano; wstępna analiza oczekuje na ponowienie."
                return self.response(start,"201 Created",{"id":oid,"status":status,"message":message,"estimate":{"min_minor":estimate.min_minor,"max_minor":estimate.max_minor,"min_pln":estimate.min_minor/100,"max_pln":estimate.max_minor/100}})
            message_match = re.fullmatch(r"/api/cloud/orders/([0-9a-f-]{36})/messages", path)
            if message_match:
                order_id = message_match.group(1)
                if method == "GET":
                    if not self.allow_message_read(user):
                        return self.response(start, "429 Too Many Requests", {"error": "rate_limited"})
                    messages = self.store.list_messages(user, order_id)
                    if messages is None:
                        return self.response(start, "404 Not Found", {"error": "order_not_found"})
                    return self.response(start, "200 OK", {"messages": messages})
                if method == "POST":
                    if not self.allow_auth(env, "messages:" + str(user["id"])):
                        return self.response(start, "429 Too Many Requests", {"error": "rate_limited"})
                    try:
                        message = self.store.create_message(user, order_id, data.get("body"))
                    except LookupError:
                        return self.response(start, "404 Not Found", {"error": "order_not_found"})
                    return self.response(start, "201 Created", {"message": message})
                return self.response(start, "405 Method Not Allowed", {"error": "method_not_allowed"})
            if path.startswith("/api/cloud/orders/") and path.endswith("/capture") and method=="POST":

                if not self.allow_auth(env,"paypal-capture:"+str(user["id"])):
                    return self.response(start,"429 Too Many Requests",{"error":"rate_limited"})
                order_id=path.split("/")[-2]
                payment_request=self.store.get_paypal_capture_request(user,order_id,data.get("paypal_order_id"))
                if not payment_request: return self.response(start,"404 Not Found",{"error":"payment_not_found"})
                if payment_request["status"]=="succeeded": return self.response(start,"200 OK",{"status":"COMPLETED","already_settled":True})
                if payment_request["status"]!="pending": return self.response(start,"409 Conflict",{"error":"payment_not_pending"})
                from api.paypal_gateway import capture_order
                captured=capture_order(paypal_order_id=payment_request["paypal_order_id"],payment_request_id=str(payment_request["id"]),order_id=str(payment_request["order_id"]),amount_minor=int(payment_request["amount_minor"]),currency=payment_request["currency"])
                return self.response(start,"200 OK",{"status":captured["status"],"message":"Capture completed; waiting for the verified PayPal webhook to update the ledger."})

            if path.startswith("/api/cloud/orders/") and path.endswith("/checkout") and method=="POST":
                if user["role"]!="admin": return self.response(start,"403 Forbidden",{"error":"admin_required"})
                if not self.allow_auth(env,"paypal-checkout:"+str(user["id"])):
                    return self.response(start,"429 Too Many Requests",{"error":"rate_limited"})
                order_id=path.split("/")[-2]
                base=os.environ.get("ASTRA_PUBLIC_BASE_URL","").rstrip("/")
                if not is_public_https_origin(base):
                    return self.response(start,"503 Service Unavailable",{"error":"checkout_not_configured"})
                payment_request=self.store.create_payment_request(user,order_id,data.get("amount_minor"))
                from api.paypal_gateway import create_order
                session=create_order(payment_request_id=str(payment_request["id"]),order_id=str(payment_request["order_id"]),amount_minor=int(payment_request["amount_minor"]),currency="PLN",customer_email=payment_request["email"],product_name="Astra — "+str(payment_request["service"]),return_url=base+"/panel/?payment=success&order_id="+str(payment_request["order_id"]),cancel_url=base+"/panel/?payment=cancelled")
                self.store.attach_paypal_order(payment_request["id"],session["id"],session["url"])
                return self.response(start,"201 Created",{"payment_request_id":payment_request["id"],"checkout_url":session["url"],"amount_minor":payment_request["amount_minor"],"currency":"PLN","provider":"paypal"})

            if path.startswith("/api/cloud/orders/") and path.endswith("/status") and method=="PATCH":
                if user["role"]!="admin": return self.response(start,"403 Forbidden",{"error":"admin_required"})
                oid=path.split("/")[-2]
                if not self.store.update_status(user,oid,data.get("status")): return self.response(start,"404 Not Found",{"error":"order_not_found"})
                return self.response(start,"200 OK",{"ok":True})
            return self.response(start,"404 Not Found",{"error":"not_found"})
        except PermissionError: return self.response(start,"403 Forbidden",{"error":"csrf_rejected"})
        except (ValueError,UnicodeDecodeError,json.JSONDecodeError): return self.response(start,"400 Bad Request",{"error":"invalid_request"})
        except Exception: return self.response(start,"503 Service Unavailable",{"error":"service_unavailable"})
