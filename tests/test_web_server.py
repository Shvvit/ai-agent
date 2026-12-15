from __future__ import annotations

import io

from api.web_app import AstraWebApp


def _request(app, path="/", method="GET"):
    captured = {}
    environ = {"PATH_INFO": path, "REQUEST_METHOD": method}
    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)
    body = b"".join(app(environ, start_response))
    return captured, body


def test_storefront_serves_only_allowlisted_assets_with_security_headers(tmp_path):
    root = tmp_path / "web"
    root.mkdir()
    (root / "index.html").write_text("<html>home</html>", encoding="utf-8")
    (root / "app.js").write_text("console.log('ok')", encoding="utf-8")
    (root / "styles.css").write_text("body{}", encoding="utf-8")
    (root / "secret.txt").write_text("private", encoding="utf-8")
    (root / "order_uploads").mkdir()
    (root / "order_uploads" / "secret.png").write_bytes(b"private")
    app = AstraWebApp(lambda env, start: [], web_root=root)
    response, body = _request(app)
    assert response["status"] == "200 OK"
    assert body == b"<html>home</html>"
    assert "Content-Security-Policy" in response["headers"]
    assert response["headers"]["X-Frame-Options"] == "DENY"
    response, body = _request(app, "/app.js")
    assert response["status"] == "200 OK"
    assert b"console.log" in body
    response, _ = _request(app, "/secret.txt")
    assert response["status"] == "404 Not Found"
    response, _ = _request(app, "/order_uploads/secret.png")
    assert response["status"] == "404 Not Found"


def test_storefront_blocks_traversal_and_non_get_methods(tmp_path):
    root = tmp_path / "web"
    root.mkdir()
    (root / "index.html").write_text("home", encoding="utf-8")
    app = AstraWebApp(lambda env, start: [], web_root=root)
    response, _ = _request(app, "/../secret.txt")
    assert response["status"] == "404 Not Found"
    response, _ = _request(app, "/index.html", "POST")
    assert response["status"] == "405 Method Not Allowed"
    response, body = _request(app, "/", "HEAD")
    assert response["status"] == "200 OK"
    assert body == b""


def test_api_routes_are_delegated_without_static_file_fallback(tmp_path):
    root = tmp_path / "web"
    root.mkdir()
    def api(environ, start_response):
        start_response("200 OK", [("Content-Type", "application/json")])
        return [b'{"status":"ok"}']
    app = AstraWebApp(api, web_root=root)
    response, body = _request(app, "/api/health")
    assert response["status"] == "200 OK"
    assert body == b'{"status":"ok"}'
