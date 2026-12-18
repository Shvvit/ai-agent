from __future__ import annotations

"""Fail-closed browser navigation policy.

This module deliberately does not automate a real browser yet. It validates
navigation destinations before a separately sandboxed browser driver is added.
"""

from dataclasses import dataclass

from security.policy import SecurityPolicy


@dataclass(frozen=True)
class NavigationRequest:
    url: str
    purpose: str = "user-requested navigation"


class BrowserPolicy:
    def __init__(self, *, network_enabled: bool = False, allowed_domains: tuple[str, ...] = ()) -> None:
        self._policy = SecurityPolicy(
            workspace=".",
            network_enabled=network_enabled,
            allowed_domains=allowed_domains,
        )

    def validate_navigation(self, request: NavigationRequest | str) -> str:
        if isinstance(request, NavigationRequest):
            url = request.url
        elif isinstance(request, str):
            url = request
        else:
            raise ValueError("Wymagany jest NavigationRequest lub URL.")
        return self._policy.validate_url(url)


__all__ = ["BrowserPolicy", "NavigationRequest"]
