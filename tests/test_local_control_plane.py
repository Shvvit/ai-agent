from __future__ import annotations

import json

from api.app import wrap_local_app


def _request(app, path, method="GET", content_length="0", host="127.0.0.1:8765"):
    captured = {}
    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)
    body = b"".join(app({"PATH_INFO": path, "REQUEST_METHOD": method, "CONTENT_LENGTH": content_length, "HTTP_HOST": host}, start_response))
    return captured, body


def test_local_control_plane_lists_all_modules_without_mutation(tmp_path):
    def fallback(environ, start_response):
        start_response("404 Not Found", [])
        return [b"missing"]
    app = wrap_local_app(fallback, tmp_path)
    response, body = _request(app, "/api/v1/modules")
    payload = json.loads(body)
    assert response["status"] == "200 OK"
    assert payload["data"]["summary"]["total"] == 14
    assert response["headers"]["Cache-Control"] == "no-store"
    assert response["headers"]["X-Content-Type-Options"] == "nosniff"


def test_local_control_plane_rejects_mutations_oversize_and_bad_paths(tmp_path):
    app = wrap_local_app(lambda env, start: [b"fallback"], tmp_path)
    response, _ = _request(app, "/api/v1/modules", "POST")
    assert response["status"] == "405 Method Not Allowed"
    response, _ = _request(app, "/api/v1/modules", content_length="999999")
    assert response["status"] == "413 Payload Too Large"
    response, _ = _request(app, "/" + "x" * 3000)
    assert response["status"] == "400 Bad Request"


def test_local_control_plane_status_and_health_are_read_only(tmp_path):
    app = wrap_local_app(lambda env, start: [b"fallback"], tmp_path)
    status, body = _request(app, "/api/v1/status")
    payload = json.loads(body)["data"]
    assert status["status"] == "200 OK"
    assert payload["local_inference"] is False
    health, _ = _request(app, "/api/v1/health")
    assert health["status"] == "200 OK"


def test_local_control_plane_rejects_dns_rebinding_host_for_all_routes(tmp_path):
    fallback_calls = []
    def fallback(environ, start_response):
        fallback_calls.append(environ.get("PATH_INFO"))
        start_response("200 OK", [])
        return [b"fallback"]
    app = wrap_local_app(fallback, tmp_path)
    for path in ("/api/v1/status", "/", "/api/health"):
        response, body = _request(app, path, host="attacker.example")
        assert response["status"] == "403 Forbidden"
        assert json.loads(body)["error"]["code"] == "host_not_allowed"
    assert fallback_calls == []


def test_local_control_plane_accepts_loopback_host_variants(tmp_path):
    app = wrap_local_app(lambda env, start: [b"fallback"], tmp_path)
    for host in ("localhost", "LOCALHOST:8765", "127.0.0.1:8765", "[::1]:8765"):
        response, _ = _request(app, "/api/v1/modules", host=host)
        assert response["status"] == "200 OK"


def test_local_control_plane_rejects_malformed_host_authorities(tmp_path):
    app = wrap_local_app(lambda env, start: [b"fallback"], tmp_path)
    for host in ("", "localhost.evil", "localhost:bad", "localhost:", "[::1]:", "user@localhost", "localhost/path", "127.0.0.1:99999"):
        response, _ = _request(app, "/api/v1/status", host=host)
        assert response["status"] == "403 Forbidden"


def test_control_plane_rejects_missing_host_header(tmp_path):
    app = wrap_local_app(lambda env, start: [b"fallback"], tmp_path)
    state, body = _request(app, "/api/v1/status", host="")
    assert state["status"] == "403 Forbidden"
    assert json.loads(body)["error"]["code"] == "host_not_allowed"
