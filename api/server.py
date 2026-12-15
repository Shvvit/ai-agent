from __future__ import annotations

import os
from pathlib import Path
from wsgiref.simple_server import make_server

from api.order_intake import OrderIntakeApp, OrderStore
from api.web_app import AstraWebApp
from core.paths import get_data_dir


def main() -> None:
    host = os.environ.get("ASTRA_API_HOST", "127.0.0.1")
    port_text = os.environ.get("ASTRA_API_PORT", "8765")
    try:
        port = int(port_text)
    except ValueError as exc:
        raise SystemExit("ASTRA_API_PORT musi być liczbą.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("ASTRA_API_PORT musi należeć do zakresu 1–65535.")

    db_path = Path(os.environ.get("ASTRA_ORDER_DB", str(get_data_dir() / "orders.db"))).expanduser().resolve()
    api_app = OrderIntakeApp(OrderStore(db_path))
    app = AstraWebApp(api_app)
    print(f"Astra Web + API nasłuchuje na http://{host}:{port} (Ctrl+C kończy pracę)")
    with make_server(host, port, app) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nZatrzymano Astra order API.")


if __name__ == "__main__":
    main()
