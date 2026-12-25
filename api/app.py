from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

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

    @staticmethod
    def _is_loopback_host(raw_host: object) -> bool:
        """Reject DNS-rebinding Host headers before serving any local route."""
        if not isinstance(raw_host, str) or not raw_host or len(raw_host) > 255 or raw_host != raw_host.strip() or raw_host.endswith(":"):
            return False
        if any(ord(char) < 33 or ord(char) == 127 for char in raw_host):
            return False
        try:
            parsed = urlsplit("//" + raw_host)
            # Host must be authority-only: no userinfo, path, query or fragment.
            if parsed.username is not None or parsed.password is not None or parsed.path or parsed.query or parsed.fragment:
                return False
            port = parsed.port
            if port is not None and not 1 <= port <= 65535:
                return False
            hostname = parsed.hostname
            if not hostname:
                return False
            normalized = hostname.rstrip(".").lower()
            if normalized == "localhost":
                return True
            return ipaddress.ip_address(normalized).is_loopback
        except ValueError:
            return False

    def __call__(self, environ, start_response):
        # Apply to both the read-only control plane and storefront routes. Without
        # this guard, a DNS-rebinding page could address the loopback server using
        # its attacker-controlled Host name from the victim's browser.
        if not self._is_loopback_host(environ.get("HTTP_HOST")):
            return self._reply(start_response, "403 Forbidden", {"ok": False, "error": {"code": "host_not_allowed", "message": "Dozwolony jest wyłącznie lokalny nagłówek Host."}})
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
            # Drain the already-bounded request body before responding. Some
            # platforms (notably Windows) reset the connection when the WSGI
            # server closes a socket with unread request bytes.
            request_stream = environ.get("wsgi.input")
            remaining = length
            while remaining > 0 and request_stream is not None:
                chunk = request_stream.read(min(remaining, 8192))
                if not chunk:
                    break
                remaining -= len(chunk)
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
