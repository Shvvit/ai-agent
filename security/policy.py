from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from tools.path_security import resolve_workspace_path


@dataclass(frozen=True)
class SecurityPolicy:
    """Fail-closed policy primitives shared by local tools.

    Network access is denied unless explicitly enabled and a domain allowlist is
    configured. This class validates intent; it does not itself perform I/O.
    """
    workspace: str
    network_enabled: bool = False
    allowed_domains: tuple[str, ...] = ()
    max_command_args: int = 64
    max_argument_chars: int = 4096

    def __post_init__(self) -> None:
        if not isinstance(self.workspace, str) or not self.workspace.strip():
            raise ValueError("workspace musi być niepustą ścieżką.")
        if not isinstance(self.network_enabled, bool):
            raise ValueError("network_enabled musi być bool.")
        if not isinstance(self.allowed_domains, tuple):
            raise ValueError("allowed_domains musi być krotką domen.")
        if isinstance(self.max_command_args, bool) or not isinstance(self.max_command_args, int) or not 1 <= self.max_command_args <= 256:
            raise ValueError("Nieprawidłowy limit argumentów.")
        if isinstance(self.max_argument_chars, bool) or not isinstance(self.max_argument_chars, int) or not 1 <= self.max_argument_chars <= 32768:
            raise ValueError("Nieprawidłowy limit długości argumentu.")
        for domain in self.allowed_domains:
            self._normalize_domain(domain)

    @staticmethod
    def _normalize_domain(domain: str) -> str:
        if not isinstance(domain, str) or not domain or len(domain) > 253:
            raise ValueError("Nieprawidłowa domena.")
        if domain.endswith(".."):
            raise ValueError("Nieprawidłowa domena.")
        normalized = domain[:-1] if domain.endswith(".") else domain
        value = normalized.encode("idna").decode("ascii").lower()
        labels = value.split(".")
        if (
            not value or len(value) > 253 or len(labels) < 2
            or value in {"localhost", "localhost.localdomain"}
            or value.endswith((".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa"))
            or any(
                not 1 <= len(label) <= 63
                or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in labels
            )
            or not re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63}", labels[-1])
        ):
            raise ValueError("Nieprawidłowa domena.")
        return value

    def resolve_path(self, relative_path: str):
        return resolve_workspace_path(self.workspace, relative_path)

    def validate_url(self, url: str) -> str:
        if not self.network_enabled:
            raise PermissionError("Dostęp sieciowy jest domyślnie wyłączony.")
        if (
            not isinstance(url, str) or not 1 <= len(url) <= 2048
            or url != url.strip()
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url)
            or "\\\\" in url
        ):
            raise ValueError("Nieprawidłowy adres URL.")
        try:
            parsed = urlsplit(url)
            port = parsed.port
            hostname = parsed.hostname
        except ValueError as exc:
            raise ValueError("Nieprawidłowy adres URL.") from exc
        if parsed.scheme.lower() != "https":
            raise PermissionError("Dozwolone są wyłącznie adresy HTTPS.")
        if parsed.username is not None or parsed.password is not None:
            raise PermissionError("Dane logowania w URL są zabronione.")
        if parsed.query or parsed.fragment:
            raise PermissionError("Parametry query i fragmenty URL wymagają osobnej, jawnej obsługi.")
        if port not in (None, 443):
            raise PermissionError("Niestandardowe porty są zabronione.")
        if not hostname:
            raise ValueError("URL nie zawiera hosta.")
        if hostname.endswith(".."):
            raise ValueError("URL zawiera nieprawidłową nazwę hosta.")
        normalized_hostname = hostname[:-1] if hostname.endswith(".") else hostname
        try:
            host = normalized_hostname.encode("idna").decode("ascii").lower()
        except UnicodeError as exc:
            raise ValueError("URL zawiera nieprawidłową nazwę hosta.") from exc
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None:
            if not address.is_global:
                raise PermissionError("Adresy IP niepubliczne są zabronione.")
            raise PermissionError("Nawigacja po adresach IP wymaga jawnego wpisu domenowego.")
        if host.endswith(".."):
            raise ValueError("URL zawiera nieprawidłową nazwę hosta.")
        labels = host.split(".")
        if any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        ):
            raise ValueError("URL zawiera nieprawidłową nazwę hosta.")
        if (
            host in {"localhost", "localhost.localdomain"}
            or host.endswith((".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa"))
            or "." not in host
        ):
            raise PermissionError("Lokalne i niekwalifikowane hosty są zabronione.")
        allowed = tuple(self._normalize_domain(item) for item in self.allowed_domains)
        if not any(host == item or host.endswith("." + item) for item in allowed):
            raise PermissionError("Domena nie znajduje się na liście dozwolonych.")
        return parsed.geturl()
