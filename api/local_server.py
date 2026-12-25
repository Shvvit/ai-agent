from __future__ import annotations

import os
import socket
import threading
from pathlib import Path
from wsgiref.simple_server import WSGIServer, make_server

from api.order_intake import OrderIntakeApp, OrderStore
from api.server import validate_bind_host
from api.app import wrap_local_app
from api.web_app import AstraWebApp
from core.paths import get_data_dir, get_order_db_path


class _ExclusiveLoopbackWSGIServer(WSGIServer):
    # Windows SO_REUSEADDR permits duplicate active binds; keep one owner per port.
    allow_reuse_address = os.name != "nt"


class _IPv6ExclusiveLoopbackWSGIServer(_ExclusiveLoopbackWSGIServer):
    address_family = socket.AF_INET6


class LocalStorefrontServer:
    """Explicitly started loopback-only storefront server owned by the desktop UI."""

    def __init__(
        self,
        *,
        host: str | None = None,
        port: int | None = None,
        database_path: str | Path | None = None,
        runtime=None,
    ) -> None:
        self.host = host or os.environ.get("ASTRA_API_HOST", "127.0.0.1")
        validate_bind_host(self.host)
        if port is None:
            try:
                port = int(os.environ.get("ASTRA_API_PORT", "8765"))
            except ValueError as exc:
                raise ValueError("ASTRA_API_PORT musi być liczbą.") from exc
        if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
            raise ValueError("Port lokalnego sklepu musi należeć do zakresu 0–65535.")
        self.port = port
        self.database_path = Path(database_path) if database_path is not None else get_order_db_path()
        self.runtime = runtime
        self._server = None
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()

    @property
    def running(self) -> bool:
        with self._lock:
            return self._server is not None and self._thread is not None and self._thread.is_alive()

    @property
    def url(self) -> str | None:
        with self._lock:
            if self._server is None or self._thread is None or not self._thread.is_alive():
                return None
            address = f"[{self.host}]" if ":" in self.host else self.host
            return f"http://{address}:{self._server.server_port}/"

    def start(self) -> str:
        with self._lock:
            if self._server is not None and self._thread is not None and self._thread.is_alive():
                address = f"[{self.host}]" if ":" in self.host else self.host
                return f"http://{address}:{self._server.server_port}/"
            if self._server is not None:
                self._server.server_close()
                self._server = None
                self._thread = None

            api = OrderIntakeApp(OrderStore(self.database_path))
            server_class = _IPv6ExclusiveLoopbackWSGIServer if ":" in self.host else _ExclusiveLoopbackWSGIServer
            web_app = AstraWebApp(api)
            control_plane_app = wrap_local_app(web_app, get_data_dir(), runtime=self.runtime)
            server = make_server(self.host, self.port, control_plane_app, server_class=server_class)
            thread = threading.Thread(
                target=server.serve_forever,
                name="astra-local-storefront",
                daemon=True,
            )
            try:
                thread.start()
            except Exception:
                server.server_close()
                raise
            self._server = server
            self._thread = thread
            address = f"[{self.host}]" if ":" in self.host else self.host
            return f"http://{address}:{server.server_port}/"

    def stop(self) -> None:
        with self._lock:
            server = self._server
            thread = self._thread
            if server is None:
                return
            server.shutdown()
            if thread is not None:
                thread.join(timeout=5)
                if thread.is_alive():
                    raise TimeoutError("Lokalny serwer sklepu nie zakończył pracy w wyznaczonym czasie.")
            server.server_close()
            self._server = None
            self._thread = None
