from __future__ import annotations

import ipaddress
import os
import socket
from wsgiref.simple_server import WSGIServer, make_server

from api.order_intake import OrderIntakeApp, OrderStore
from api.web_app import AstraWebApp
from api.app import wrap_local_app
from core.paths import get_data_dir, get_order_db_path


def validate_bind_host(host: str) -> str:
    """Reject non-loopback binds: this development server has no admin auth or TLS."""
    if host == "localhost":
        return host
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("Serwer developerski może nasłuchiwać wyłącznie na localhost lub adresie loopback.") from exc
    if not address.is_loopback:
        raise ValueError("Publiczny interfejs sieciowy jest zablokowany dla serwera developerskiego.")
    return host


class IPv6WSGIServer(WSGIServer):
    address_family = socket.AF_INET6


def create_server(host: str, port: int, app):
    validate_bind_host(host)
    server_class = IPv6WSGIServer if ":" in host else WSGIServer
    return make_server(host, port, app, server_class=server_class)


def main() -> None:
    host = os.environ.get("ASTRA_API_HOST", "127.0.0.1")
    try:
        validate_bind_host(host)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    port_text = os.environ.get("ASTRA_API_PORT", "8765")
    try:
        port = int(port_text)
    except ValueError as exc:
        raise SystemExit("ASTRA_API_PORT musi być liczbą.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("ASTRA_API_PORT musi należeć do zakresu 1–65535.")

    db_path = get_order_db_path()
    api_app = OrderIntakeApp(OrderStore(db_path))
    app = wrap_local_app(AstraWebApp(api_app), get_data_dir())
    display_host = f"[{host}]" if ":" in host else host
    print(f"Astra Web + API nasłuchuje na http://{display_host}:{port} (Ctrl+C kończy pracę)")
    with create_server(host, port, app) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nZatrzymano Astra order API.")


if __name__ == "__main__":
    main()
