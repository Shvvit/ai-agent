from __future__ import annotations

import pytest

from sandbox.permissions import SandboxPermissions
from sandbox.resource_limits import ResourceLimits
from security.policy import SecurityPolicy
from tools.browser import BrowserPolicy, NavigationRequest
from tools.process_manager import ProcessManager


def test_browser_policy_is_disabled_by_default():
    with pytest.raises(PermissionError, match="domyślnie wyłączony"):
        BrowserPolicy().validate_navigation("https://example.com")


def test_browser_policy_requires_exact_or_subdomain_allowlist():
    browser = BrowserPolicy(network_enabled=True, allowed_domains=("example.com",))
    assert browser.validate_navigation(NavigationRequest("https://docs.example.com/path")) == "https://docs.example.com/path"
    with pytest.raises(PermissionError):
        browser.validate_navigation("https://example.com.attacker.test/")
    with pytest.raises(PermissionError):
        browser.validate_navigation("https://attacker.test/")


@pytest.mark.parametrize("url", [
    "http://example.com", "https://user:pass@example.com",
    "https://127.0.0.1/", "https://[::1]/", "https://localhost/",
    "https://example.com:8443/", "https://example.com:bad/", "https://example.com:99999/",
    "https://[invalid-ipv6]/", "https://bad_label.example.com/",
    "https://-bad.example.com/", "https://bad-.example.com/",
    "https://example..com/", "https://example.com../", "https://example.com/?q=x",
])
def test_browser_policy_rejects_unsafe_urls(url):
    browser = BrowserPolicy(network_enabled=True, allowed_domains=("example.com",))
    with pytest.raises((PermissionError, ValueError)):
        browser.validate_navigation(url)


def test_security_policy_rejects_non_public_hosts_and_non_https():
    policy = SecurityPolicy(".", network_enabled=True, allowed_domains=("example.com",))
    for url in (
        "http://example.com", "https://192.168.1.1", "https://127.0.0.1", "https://localhost",
        "https://example.com\\\\@evil.com", "https://example.com/a b",
        "https://example.com/\\x7f", "https://example.com../path",
        "https://example.com.123/path",
    ):
        with pytest.raises((PermissionError, ValueError)):
            policy.validate_url(url)


def test_sandbox_permissions_are_least_privilege_by_default():
    permissions = SandboxPermissions()
    permissions.require("read_workspace")
    with pytest.raises(PermissionError):
        permissions.require("network")
    with pytest.raises(PermissionError):
        permissions.require("host_process_control")


def test_sandbox_permissions_reject_unknown_capability():
    with pytest.raises(ValueError):
        SandboxPermissions().require("root")


def test_resource_limits_validate_types_and_bounds():
    assert ResourceLimits().memory_bytes == 512 * 1024 * 1024
    with pytest.raises(ValueError):
        ResourceLimits(memory_bytes=0)
    with pytest.raises(ValueError):
        ResourceLimits(cpu_seconds=True)
    with pytest.raises(ValueError):
        ResourceLimits.from_mapping({"unbounded": True})


def test_process_manager_uses_managed_computer_contract():
    assert issubclass(ProcessManager, __import__("tools.managed_computer", fromlist=["ManagedComputer"]).ManagedComputer)


@pytest.mark.parametrize("domain", [
    "example.com..", "bad_label.example", "-bad.example",
    "bad-.example", "example.123", "example..com",
])
def test_security_policy_rejects_malformed_allowlist_domains(domain):
    with pytest.raises(ValueError):
        SecurityPolicy(".", network_enabled=True, allowed_domains=(domain,))


@pytest.mark.parametrize("domain", [
    "localhost", "localhost.localdomain", "db.localdomain",
    "printer.local", "service.internal", "nas.lan", "router.home.arpa",
])
def test_security_policy_rejects_local_domain_allowlists(domain):
    with pytest.raises(ValueError):
        SecurityPolicy(".", network_enabled=True, allowed_domains=(domain,))


@pytest.mark.parametrize("url", [
    "https://db.localdomain/", "https://printer.local/",
    "https://service.internal/", "https://nas.lan/",
    "https://router.home.arpa/",
])
def test_security_policy_rejects_local_domain_targets(url):
    policy = SecurityPolicy(".", network_enabled=True, allowed_domains=("example.com",))
    with pytest.raises(PermissionError):
        policy.validate_url(url)
