from __future__ import annotations

import json

import pytest

from api.app import LocalControlPlaneApp
from api.server import validate_bind_host


class Downstream:
    def __init__(self):
        self.calls = 0

    def __call__(self, environ, start_response):
        self.calls += 1
        start_response("204 No Content", [("Content-Length", "0")])
        return [b""]


def request(app, path="/api/v1/status", *, method="GET", length="0", host="127.0.0.1:8765", extra=None):
    state = {}

    def start_response(status, headers):
        state["status"] = status
        state["headers"] = dict(headers)

    environ = {"PATH_INFO": path, "REQUEST_METHOD": method, "CONTENT_LENGTH": length, "HTTP_HOST": host}
    environ.update(extra or {})
    body = b"".join(app(environ, start_response))
    return state, body


def test_status_endpoint_is_read_only_and_truthfully_reports_offline(monkeypatch, tmp_path):
    monkeypatch.delenv("AI_ENABLED", raising=False)
    downstream = Downstream()
    app = LocalControlPlaneApp(downstream, tmp_path)
    state, body = request(app)
    payload = json.loads(body)
    assert state["status"] == "200 OK"
    assert payload["ok"] is True
    assert payload["schema_version"] == 1
    assert payload["data"]["mode"] == "offline"
    assert payload["data"]["ai_enabled"] is False
    assert payload["data"]["local_inference"] is False
    assert downstream.calls == 0


def test_ai_flag_is_reported_as_requested_not_as_confirmed_configuration(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_ENABLED", "true")
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app)
    assert state["status"] == "200 OK"
    assert json.loads(body)["data"]["mode"] == "remote_requested"


def test_module_catalog_endpoint_has_stable_envelope(tmp_path):
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app, "/api/v1/modules")
    payload = json.loads(body)
    assert state["status"] == "200 OK"
    assert payload["ok"] is True
    assert payload["schema_version"] == 1
    assert {item["key"] for item in payload["data"]["modules"]} >= {"core", "ai_gateway", "agents"}


def test_health_endpoint_returns_bounded_resource_snapshot(tmp_path):
    app = LocalControlPlaneApp(Downstream(), tmp_path / "health")
    state, body = request(app, "/api/v1/health")
    payload = json.loads(body)
    assert state["status"] == "200 OK"
    assert payload["ok"] is True
    assert payload["data"]["memory_total_bytes"] > 0
    assert payload["data"]["disk_total_bytes"] > 0


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
def test_control_plane_rejects_mutating_methods(method, tmp_path):
    downstream = Downstream()
    app = LocalControlPlaneApp(downstream, tmp_path)
    state, body = request(app, method=method)
    assert state["status"] == "405 Method Not Allowed"
    assert json.loads(body)["error"]["code"] == "method_not_allowed"
    assert downstream.calls == 0


def test_head_returns_headers_without_body(tmp_path):
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app, method="HEAD")
    assert state["status"] == "200 OK"
    assert body == b""
    assert int(state["headers"]["Content-Length"]) > 0


@pytest.mark.parametrize("length", ["-1", "16385", "not-a-number"])
def test_oversized_or_invalid_content_length_is_rejected(length, tmp_path):
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app, length=length)
    assert state["status"] == "413 Payload Too Large"
    assert json.loads(body)["error"]["code"] == "payload_too_large"


@pytest.mark.parametrize("path", [None, "x" * 2049, "/bad\\path", "/bad\x00path"])
def test_malformed_paths_are_rejected(path, tmp_path):
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app, path=path)
    assert state["status"] == "400 Bad Request"
    assert json.loads(body)["error"]["code"] == "invalid_path"


def test_unknown_routes_fall_through_to_existing_web_app(tmp_path):
    downstream = Downstream()
    app = LocalControlPlaneApp(downstream, tmp_path)
    state, body = request(app, "/existing-route")
    assert state["status"] == "204 No Content"
    assert body == b""
    assert downstream.calls == 1


def test_health_failure_is_sanitized(monkeypatch, tmp_path):
    def fail(_path):
        raise OSError("private filesystem path and details")

    monkeypatch.setattr("api.app.collect_health", fail)
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app, "/api/v1/health")
    assert state["status"] == "503 Service Unavailable"
    assert "private filesystem" not in body.decode()


@pytest.mark.parametrize("host", ["0.0.0.0", "192.0.2.1", "::"])
def test_server_rejects_non_loopback_bind_addresses(host):
    with pytest.raises(ValueError):
        validate_bind_host(host)


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
def test_server_accepts_loopback_bind_addresses(host):
    assert validate_bind_host(host) == host


def test_control_plane_payload_limit_does_not_change_legacy_routes(tmp_path):
    downstream = Downstream()
    app = LocalControlPlaneApp(downstream, tmp_path)
    state, body = request(app, "/existing-route", method="POST", length="20000")
    assert state["status"] == "204 No Content"
    assert body == b""
    assert downstream.calls == 1


def test_runtime_endpoint_reports_only_injected_runtime_state(tmp_path):
    class Runtime:
        def health(self):
            return {"total": 14, "healthy": True, "states": {"running": 3}}

    app = LocalControlPlaneApp(Downstream(), tmp_path, runtime=Runtime())
    state, body = request(app, "/api/v1/runtime")
    payload = json.loads(body)
    assert state["status"] == "200 OK"
    assert payload["data"]["healthy"] is True
    assert payload["data"]["total"] == 14


def test_runtime_endpoint_fails_closed_when_not_wired(tmp_path):
    app = LocalControlPlaneApp(Downstream(), tmp_path)
    state, body = request(app, "/api/v1/runtime")
    assert state["status"] == "503 Service Unavailable"
    assert json.loads(body)["error"]["code"] == "runtime_unavailable"
