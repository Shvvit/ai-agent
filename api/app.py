from __future__ import annotations

import json
import os
from pathlib import Path

import psutil
from typing import Callable

from core.health import collect_health
from core.module_catalog import DEFAULT_MODULE_CATALOG


class LocalControlPlaneApp:
    """Read-only status endpoints for the loopback-only development server."""

    def __init__(self, app: Callable, data_dir: str | Path, runtime=None) -> None:
        self.app = app
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.runtime = runtime

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        if not isinstance(path, str) or len(path) > 2048 or "\x00" in path or "\\" in path:
            return self._reply(start_response, "400 Bad Request", {"ok": False, "error": {"code": "invalid_path", "message": "Nieprawidłowa ścieżka."}})
        if path not in {"/api/v1/status", "/api/v1/modules", "/api/v1/health", "/api/v1/runtime"}:
            return self.app(environ, start_response)
        raw_length = environ.get("CONTENT_LENGTH", "0") or "0"
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            length = 16_385
        if length < 0 or length > 16_384:
            return self._reply(start_response, "413 Payload Too Large", {"ok": False, "error": {"code": "payload_too_large", "message": "Żądanie przekracza limit rozmiaru."}})
        raw_method = environ.get("REQUEST_METHOD", "GET")
        method = raw_method.upper() if isinstance(raw_method, str) else ""
        if method not in {"GET", "HEAD"}:
            return self._reply(start_response, "405 Method Not Allowed", {"ok": False, "error": {"code": "method_not_allowed", "message": "Dozwolone są wyłącznie GET i HEAD."}})
        if path == "/api/v1/modules":
            data = DEFAULT_MODULE_CATALOG.to_dict()
        elif path == "/api/v1/runtime":
            if self.runtime is None:
                return self._reply(start_response, "503 Service Unavailable", {"ok": False, "error": {"code": "runtime_unavailable", "message": "Runtime modułów nie jest podłączony do tego procesu."}})
            try:
                data = self.runtime.health()
            except Exception:
                return self._reply(start_response, "503 Service Unavailable", {"ok": False, "error": {"code": "runtime_unavailable", "message": "Stan runtime jest chwilowo niedostępny."}})
        elif path == "/api/v1/health":
            try:
                data = collect_health(self.data_dir).to_dict()
            except (OSError, psutil.Error):
                return self._reply(start_response, "503 Service Unavailable", {"ok": False, "error": {"code": "health_unavailable", "message": "Lokalny pomiar zasobów jest chwilowo niedostępny."}})
        else:
            summary = DEFAULT_MODULE_CATALOG.readiness_summary()
            ai_enabled = os.environ.get("AI_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
            data = {"application": "Astra AI", "schema_version": 1, "mode": "remote_requested" if ai_enabled else "offline", "ai_enabled": ai_enabled, "local_inference": False, "module_summary": summary}
        return self._reply(start_response, "200 OK", {"ok": True, "schema_version": 1, "data": data}, head=method == "HEAD")

    @staticmethod
    def _reply(start_response, status: str, payload: dict, *, head: bool = False):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        headers = [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")]
        start_response(status, headers)
        return [b"" if head else body]


def wrap_local_app(app: Callable, data_dir: str | Path, runtime=None) -> LocalControlPlaneApp:
    return LocalControlPlaneApp(app, data_dir, runtime=runtime)
