from __future__ import annotations

import atexit
import json
import logging
import os
import signal
import socket
import time
import threading
from typing import Any

from api.cloud import CloudStore

_STOP = False
_LOG = logging.getLogger("astra.cloud_worker")
_ALLOWED_DETAILS = {
    "website": {"landing", "business", "portfolio", "store"},
    "app": {"dashboard", "booking", "client", "custom"},
    "automation": {"workflow", "integration", "reports", "custom"},
}
_ALLOWED_STYLES = {"modern", "elegant", "bold", "friendly"}
_ALLOWED_COMPLEXITIES = {"simple", "standard", "advanced"}


def _stop(*_args: object) -> None:
    global _STOP
    _STOP = True


def review_order(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a deterministic intake brief; never executes customer code or calls an AI."""
    if not isinstance(payload, dict):
        raise ValueError("invalid_job_payload")
    try:
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ValueError("invalid_job_payload") from None
    if len(encoded) > 32768:
        raise ValueError("invalid_job_payload")

    service = payload.get("service")
    if not isinstance(service, str) or service not in _ALLOWED_DETAILS:
        raise ValueError("unsupported_service")
    detail = payload.get("detail")
    style = payload.get("style")
    description = payload.get("description", "")
    requirements = payload.get("requirements", {})
    complexity = payload.get("complexity")
    if not all(isinstance(value, str) for value in (detail, style, description, complexity)):
        raise ValueError("invalid_job_fields")
    if detail not in _ALLOWED_DETAILS[service]:
        raise ValueError("unsupported_detail")
    if style not in _ALLOWED_STYLES:
        raise ValueError("unsupported_style")
    if complexity not in _ALLOWED_COMPLEXITIES:
        raise ValueError("unsupported_complexity")
    if len(description) > 1500:
        raise ValueError("description_too_long")

    required = {
        "website": ("pages", "features"),
        "app": ("users", "workflow"),
        "automation": ("current_tools", "trigger"),
    }[service]
    if not isinstance(requirements, dict) or set(requirements) != set(required):
        raise ValueError("invalid_requirements")
    if any(not isinstance(value, str) or len(value) > 500 for value in requirements.values()):
        raise ValueError("invalid_requirements")
    missing = [key for key in required if not requirements[key].strip()]

    minimum = payload.get("estimate_min_minor")
    maximum = payload.get("estimate_max_minor")
    if (
        type(minimum) is not int or type(maximum) is not int
        or minimum < 0 or maximum < minimum or maximum > 10_000_000
    ):
        raise ValueError("invalid_estimate")
    return {
        "kind": "order_intake_review",
        "version": 1,
        "service": service,
        "complexity": complexity,
        "style": style,
        "detail": detail,
        "requirements": requirements,
        "missing_information": missing,
        "description_present": bool(description.strip()),
        "estimate_minor": {"minimum": minimum, "maximum": maximum, "currency": "PLN"},
        "next_action": "manual_scope_review" if missing or not description.strip() else "prepare_human_approved_proposal",
        "execution_policy": "no_customer_code_execution_no_ai_no_external_contact",
    }


def run_once(store: CloudStore, worker_id: str) -> bool:
    job = store.claim_job(worker_id)
    if not job:
        return False
    try:
        if job["job_type"] != "order_intake_review":
            raise ValueError("unsupported_job_type")
        result = review_order(job["payload"])
        if not store.complete_job(job["id"], worker_id, result):
            raise RuntimeError("job_lease_lost")
    except Exception as exc:
        store.fail_job(job["id"], worker_id, type(exc).__name__)
        _LOG.warning("Cloud job failed; job_id=%s error_type=%s", job["id"], type(exc).__name__)
    return True


def run_worker_loop(store: CloudStore, worker_id: str, stop_event: threading.Event, interval: int = 5) -> None:
    interval = max(2, min(60, int(interval)))
    _LOG.info("Astra cloud intake worker started")
    while not stop_event.is_set():
        try:
            store.recover_expired_jobs()
            processed = run_once(store, worker_id)
        except Exception as exc:
            _LOG.error("Cloud worker cycle failed; error_type=%s", type(exc).__name__)
            processed = False
        if not processed:
            stop_event.wait(interval)


_BACKGROUND_LOCK = threading.Lock()
_BACKGROUND_THREAD: threading.Thread | None = None
_BACKGROUND_STOP: threading.Event | None = None


def start_embedded_worker(store: CloudStore) -> bool:
    """Start one bounded intake worker inside the web process; never starts model inference."""
    global _BACKGROUND_THREAD, _BACKGROUND_STOP
    with _BACKGROUND_LOCK:
        if _BACKGROUND_THREAD is not None and _BACKGROUND_THREAD.is_alive():
            return False
        interval = max(2, min(60, int(os.environ.get("ASTRA_WORKER_POLL_SECONDS", "5"))))
        worker_id = os.environ.get("ASTRA_WORKER_ID") or f"{socket.gethostname()}-{os.getpid()}-web"
        stop_event = threading.Event()
        thread = threading.Thread(
            target=run_worker_loop,
            args=(store, worker_id[:120], stop_event, interval),
            name="astra-cloud-intake-worker",
            daemon=True,
        )
        _BACKGROUND_STOP = stop_event
        _BACKGROUND_THREAD = thread
        atexit.register(stop_event.set)
        thread.start()
        return True


def main() -> None:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("DATABASE_URL is required")
    interval = max(2, min(60, int(os.environ.get("ASTRA_WORKER_POLL_SECONDS", "5"))))
    worker_id = os.environ.get("ASTRA_WORKER_ID") or f"{socket.gethostname()}-{os.getpid()}"
    store = CloudStore(url)
    store.initialize()
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop_event.set())
    signal.signal(signal.SIGINT, lambda *_: stop_event.set())
    run_worker_loop(store, worker_id[:120], stop_event, interval)


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    main()
