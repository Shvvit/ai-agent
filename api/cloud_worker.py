from __future__ import annotations

import json
import logging
import os
import signal
import socket
import time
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
    if not isinstance(payload, dict) or len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > 32768:
        raise ValueError("invalid_job_payload")
    service = payload.get("service")
    if service not in {"website", "app", "automation"}:
        raise ValueError("unsupported_service")
    detail = payload.get("detail")
    style = payload.get("style")
    description = payload.get("description", "")
    requirements = payload.get("requirements", {})
    complexity = payload.get("complexity")
    if not all(isinstance(v, str) for v in (detail, style, description, complexity)):
        raise ValueError("invalid_job_fields")
    if not isinstance(requirements, dict):
        raise ValueError("invalid_requirements")
    required = {
        "website": ["pages", "features"],
        "app": ["users", "workflow"],
        "automation": ["current_tools", "trigger"],
    }[service]
    missing = [key for key in required if key not in requirements or requirements[key] in ("", None, [])]
    minimum = payload.get("estimate_min_minor")
    maximum = payload.get("estimate_max_minor")
    if not isinstance(minimum, int) or not isinstance(maximum, int) or minimum < 0 or maximum < minimum:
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


def main() -> None:
    global _STOP
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("DATABASE_URL is required")
    interval = max(2, min(60, int(os.environ.get("ASTRA_WORKER_POLL_SECONDS", "5"))))
    worker_id = os.environ.get("ASTRA_WORKER_ID") or f"{socket.gethostname()}-{os.getpid()}"
    store = CloudStore(url)
    store.initialize()
    _LOG.info("Astra cloud intake worker started")
    while not _STOP:
        try:
            store.recover_expired_jobs()
            if not run_once(store, worker_id):
                time.sleep(interval)
        except Exception as exc:
            _LOG.error("Cloud worker cycle failed; error_type=%s", type(exc).__name__)
            time.sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    main()
