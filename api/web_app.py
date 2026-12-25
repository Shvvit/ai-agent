from __future__ import annotations

import mimetypes
from pathlib import Path, PurePosixPath
from typing import Any, Callable


class AstraWebApp:
    """Same-origin static storefront plus the private order-intake API."""

    _ASSETS = {"index.html", "app.js", "styles.css"}
    _CSP = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' blob: data:; font-src 'self' data:; connect-src 'self'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )

    def __init__(self, api_app: Callable[..., Any], *, web_root: str | Path | None = None) -> None:
        self.api_app = api_app
        self.web_root = (Path(web_root) if web_root else Path(__file__).resolve().parents[1] / "apps" / "web").resolve()

    def _respond(self, start_response, status: str, body: bytes, content_type: str, *, head: bool = False):
        headers = [
            ("Content-Type", content_type),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "no-referrer"),
            ("Content-Security-Policy", self._CSP),
            ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
        ]
        start_response(status, headers)
        return [b"" if head else body]

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "/")
        if path == "/api" or path.startswith("/api/"):
            return self.api_app(environ, start_response)

        method = environ.get("REQUEST_METHOD", "GET").upper()
        if method not in {"GET", "HEAD"}:
            return self._respond(start_response, "405 Method Not Allowed", b"Method not allowed", "text/plain; charset=utf-8")
        if not isinstance(path, str) or "\\" in path or "\x00" in path:
            return self._respond(start_response, "400 Bad Request", b"Bad path", "text/plain; charset=utf-8", head=method == "HEAD")
        relative = "index.html" if path == "/" else path.lstrip("/")
        parsed = PurePosixPath(relative)
        if parsed.is_absolute() or any(part in {"", ".", ".."} for part in parsed.parts):
            return self._respond(start_response, "404 Not Found", b"Not found", "text/plain; charset=utf-8", head=method == "HEAD")
        if len(parsed.parts) != 1 or parsed.name not in self._ASSETS:
            return self._respond(start_response, "404 Not Found", b"Not found", "text/plain; charset=utf-8", head=method == "HEAD")
        target = (self.web_root / parsed.name).resolve()
        if not target.is_relative_to(self.web_root) or not target.is_file():
            return self._respond(start_response, "404 Not Found", b"Not found", "text/plain; charset=utf-8", head=method == "HEAD")
        try:
            body = target.read_bytes()
        except OSError:
            return self._respond(start_response, "503 Service Unavailable", b"Unavailable", "text/plain; charset=utf-8", head=method == "HEAD")
        guessed, _ = mimetypes.guess_type(target.name)
        content_type = (guessed or "application/octet-stream")
        if content_type.startswith("text/") or content_type in {"application/javascript"}:
            content_type += "; charset=utf-8"
        cache = "no-store" if target.name == "index.html" else "public, max-age=300"
        headers = [
            ("Content-Type", content_type),
            ("Content-Length", str(len(body))),
            ("Cache-Control", cache),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "no-referrer"),
            ("Content-Security-Policy", self._CSP),
            ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
        ]
        start_response("200 OK", headers)
        return [b"" if method == "HEAD" else body]
