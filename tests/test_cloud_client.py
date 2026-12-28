from __future__ import annotations

import uuid

import pytest

from api.cloud_client import AstraCloudClient, CloudClientError


ORDER_ID = str(uuid.uuid4())


class Response:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeHttpClient:
    def __init__(self, **kwargs):
        self.calls = []
        self.responses = []
        self.cookies = type("Cookies", (), {"clear": lambda _self: None})()
        self.closed = False

    def get(self, path, **kwargs):
        self.calls.append(("GET", path, kwargs))
        return self.responses.pop(0)

    def post(self, path, **kwargs):
        self.calls.append(("POST", path, kwargs))
        return self.responses.pop(0)

    def close(self):
        self.closed = True


def _client(monkeypatch):
    import api.cloud_client as module

    monkeypatch.setattr(module.httpx, "Client", FakeHttpClient)
    client = AstraCloudClient("https://cloud.example.test")
    client.http.responses = [
        Response(200, {"user": {"id": "u1"}, "csrf": "a" * 43})
    ]
    client.login("user@example.test", "a sufficiently long password")
    return client


def test_cloud_client_lists_messages_for_valid_order(monkeypatch):
    client = _client(monkeypatch)
    expected = [{"id": "m1", "body": "Hello"}]
    client.http.responses.append(Response(200, {"messages": expected}))

    assert client.list_messages(ORDER_ID) == expected
    method, path, _kwargs = client.http.calls[-1]
    assert method == "GET"
    assert path == f"/api/cloud/orders/{ORDER_ID}/messages"


def test_cloud_client_sends_message_with_csrf_and_trimmed_body(monkeypatch):
    client = _client(monkeypatch)
    expected = {"id": "m1", "body": "Hello"}
    client.http.responses.append(Response(201, {"message": expected}))

    assert client.create_message(ORDER_ID, "  Hello  ") == expected
    method, path, kwargs = client.http.calls[-1]
    assert method == "POST"
    assert path == f"/api/cloud/orders/{ORDER_ID}/messages"
    assert kwargs["json"] == {"body": "Hello"}
    assert kwargs["headers"]["X-CSRF-Token"] == "a" * 43


@pytest.mark.parametrize("body", ["", "  ", "x" * 4001, "bad\x00body", None])
def test_cloud_client_rejects_invalid_message_before_network(monkeypatch, body):
    client = _client(monkeypatch)
    call_count = len(client.http.calls)

    with pytest.raises(ValueError):
        client.create_message(ORDER_ID, body)

    assert len(client.http.calls) == call_count


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, "not active"),
        (403, "rejected"),
        (404, "not found"),
        (429, "rate limit"),
        (503, "Could not send"),
    ],
)
def test_cloud_client_maps_message_send_failures(monkeypatch, status, expected):
    client = _client(monkeypatch)
    client.http.responses.append(Response(status, {}))

    with pytest.raises(CloudClientError, match=expected):
        client.create_message(ORDER_ID, "Hello")


def test_cloud_client_rejects_invalid_order_ids_without_network(monkeypatch):
    client = _client(monkeypatch)
    call_count = len(client.http.calls)

    with pytest.raises(ValueError, match="order id"):
        client.list_messages("../../other-tenant")

    assert len(client.http.calls) == call_count


def test_cloud_client_rejects_malformed_message_response(monkeypatch):
    client = _client(monkeypatch)
    client.http.responses.append(Response(200, {"messages": "not-a-list"}))

    with pytest.raises(CloudClientError, match="Invalid cloud message response"):
        client.list_messages(ORDER_ID)


def test_cloud_client_rejects_non_object_response_envelope(monkeypatch):
    client = _client(monkeypatch)
    client.http.responses.append(Response(200, []))

    with pytest.raises(CloudClientError, match="Invalid cloud response"):
        client.list_messages(ORDER_ID)


def test_cloud_client_rejects_invalid_json_response(monkeypatch):
    class InvalidJsonResponse(Response):
        def json(self):
            raise ValueError("invalid json")

    client = _client(monkeypatch)
    client.http.responses.append(InvalidJsonResponse(200, {}))

    with pytest.raises(CloudClientError, match="Invalid cloud response"):
        client.list_messages(ORDER_ID)
