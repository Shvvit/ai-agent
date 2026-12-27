from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit


_LOCAL_SUFFIXES = (".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa")
_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_TLD = re.compile(r"^(?:[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63})$")


def is_public_https_url(value: object, *, max_length: int = 2048) -> bool:
    """Fail closed on payment return URLs that point at local or private hosts.

    This is syntax/address classification, not DNS resolution. Query strings are
    permitted for provider state; credentials, fragments and non-default ports
    are rejected.
    """
    if (
        not isinstance(value, str) or not 1 <= len(value) <= max_length
        or value != value.strip()
        or any(ord(char) < 33 or ord(char) == 127 or char.isspace() for char in value)
        or "\\" in value
    ):
        return False
    try:
        parsed = urlsplit(value)
        port = parsed.port
        hostname = parsed.hostname
    except ValueError:
        return False
    if (
        parsed.scheme.lower() != "https" or not hostname
        or parsed.username is not None or parsed.password is not None
        or port not in (None, 443) or parsed.fragment
    ):
        return False
    raw_host = hostname.lower()
    if raw_host.endswith("..") or "%" in raw_host:
        return False
    normalized = raw_host[:-1] if raw_host.endswith(".") else raw_host
    try:
        host = normalized.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        return address.is_global
    labels = host.split(".")
    return bool(
        0 < len(host) <= 253 and len(labels) >= 2
        and host not in {"localhost", "localhost.localdomain", "local"}
        and not host.endswith(_LOCAL_SUFFIXES)
        and all(1 <= len(label) <= 63 and _LABEL.fullmatch(label) for label in labels)
        and _TLD.fullmatch(labels[-1])
    )
