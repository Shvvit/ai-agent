from __future__ import annotations

import json

from api.app import wrap_local_app


def _request(app, path, method="GET", content_length="0"):
    captured = {}
    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)
    body = b"".join(app({"PATH_INFO": path, "REQUEST_METHOD": method, "CONTENT_LENGTH": content_length}, start_response))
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
