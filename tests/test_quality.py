from __future__ import annotations

import pytest

from business.quality import inspect_static_html


def _page(body: str) -> str:
    return (
        '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Example</title></head><body><main>'
        '<h1>Example</h1>' + body + '</main></body></html>'
    )


def test_static_html_quality_accepts_generated_safe_page(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page('<a href="#contact">Contact</a>'), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is True
    assert not report["failures"]


def test_static_html_quality_rejects_active_content_and_unsafe_links(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page(
        '<script>alert(1)</script><a href="javascript:alert(1)" onclick="run()">bad</a>'
    ), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("forbidden element" in item for item in report["failures"])
    assert any("unsafe URL" in item for item in report["failures"])
    assert any("inline event" in item for item in report["failures"])


def test_static_html_quality_rejects_unsafe_attributes_and_accessibility_defects(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page(
        '<img src="javascript:alert(1)"><a target="_blank" href="https://example.com">x</a>'
        '<h3>Skipped level</h3><div id="dup"></div><div id="dup"></div>'
        '<div style="background:url(https://evil.example/x)"></div>'
    ), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("unsafe URL attribute" in item for item in report["failures"])
    assert any("alt text" in item for item in report["failures"])
    assert any("noopener" in item for item in report["failures"])
    assert any("heading hierarchy" in item for item in report["failures"])
    assert any("duplicate element id" in item for item in report["failures"])
    assert any("unsafe inline CSS" in item for item in report["failures"])


def test_static_html_quality_rejects_missing_semantics(tmp_path):
    page = tmp_path / "index.html"
    page.write_text("<html><body>plain text</body></html>", encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("missing <main>" in item for item in report["failures"])
    assert any("viewport" in item for item in report["failures"])
    assert any("document language" in item for item in report["failures"])


def test_static_html_quality_rejects_oversized_and_invalid_utf8(tmp_path):
    page = tmp_path / "index.html"
    page.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
    assert inspect_static_html(page)["passed"] is False
    page.write_bytes(bytes([255]))
    assert inspect_static_html(page)["passed"] is False


def test_static_html_quality_rejects_embedded_content_and_external_css_fetches(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page(
        '<iframe srcdoc="<script>run()</script>"></iframe>'
        '<style>@import url(https://evil.example/x);</style>'
        '<img src="https://example.com/a.png" srcset="https://evil.example/b.png 2x" alt="x">'
    ), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("forbidden element" in item for item in report["failures"])
    assert any("srcdoc" in item for item in report["failures"])
    assert any("unsafe CSS" in item for item in report["failures"])
    assert any("srcset" in item for item in report["failures"])


def test_static_html_quality_rejects_invalid_port_and_backslash_url(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page(
        '<a href="https://example.com:bad/path">bad port</a>'
        '<a href="https://example.com\\\\@evil.example/">bad slash</a>'
    ), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("unsafe URL" in item for item in report["failures"])


def test_static_html_quality_rejects_unbalanced_or_duplicate_document_structure(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(
        '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width"><title>x</title>'
        '</head><body><main><h1>x</h1><a href="#x">x</a></main><main></body></html>',
        encoding="utf-8",
    )
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("multiple <main>" in item for item in report["failures"])
    assert any("unbalanced HTML" in item for item in report["failures"])


def test_static_html_quality_rejects_unclosed_elements_and_bad_viewport(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(
        '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="initial-scale=1"><title>x</title>'
        '</head><body><main><h1>x</h1><a href="#x">x</a></main>',
        encoding="utf-8",
    )
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("unclosed HTML elements" in item for item in report["failures"])
    assert any("width=device-width" in item for item in report["failures"])


def test_quality_allows_scroll_behavior_but_rejects_legacy_behavior_property(tmp_path):
    safe = tmp_path / "safe.html"
    safe.write_text(
        '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Demo</title>'
        '<style>.x{scroll-behavior:auto}</style></head><body><main><h1>Demo</h1>'
        '<a href="#end">Go</a><p id="end">End</p></main></body></html>',
        encoding="utf-8",
    )
    assert inspect_static_html(safe)["passed"] is True
    unsafe = tmp_path / "unsafe.html"
    unsafe.write_text(
        '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Demo</title>'
        '<style>.x{behavior:none}</style></head><body><main><h1>Demo</h1>'
        '<a href="#end">Go</a><p id="end">End</p></main></body></html>',
        encoding="utf-8",
    )
    assert inspect_static_html(unsafe)["passed"] is False



def test_static_html_quality_rejects_comment_obfuscated_css_tokens(tmp_path):
    cases = [
        '<div style="background:u/**/rl(https://evil.example/x)"></div>',
        '<style>.x{background:u/**/rl(https://evil.example/x)}</style>',
        '<style>@/**/import url(https://evil.example/x);</style>',
        '<div style="behav/**/ior:none"></div>',
    ]
    for index, payload in enumerate(cases):
        page = tmp_path / f"obfuscated-css-{index}.html"
        page.write_text(_page(payload + '<a href="#end">Go</a>'), encoding="utf-8")
        report = inspect_static_html(page)
        assert report["passed"] is False
        assert any("unsafe CSS" in item or "unsafe inline CSS" in item for item in report["failures"])



def test_static_html_quality_rejects_all_remote_assets_and_form_controls(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page(
        '<img src="https://cdn.example/image.png" alt="remote">'
        '<link rel="stylesheet" href="https://cdn.example/site.css">'
        '<form action="https://evil.example/collect"><input name="email"><button>Send</button></form>'
        '<svg><use href="https://cdn.example/icon.svg#x"></use></svg>'
    ), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("external resource" in item for item in report["failures"])
    assert any("image elements" in item for item in report["failures"])
    assert any("forbidden element" in item for item in report["failures"])


def test_static_html_quality_rejects_background_tracking_and_link_reporting_attributes(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page(
        '<table background="https://tracker.example/pixel.png"><tr><td>content</td></tr></table>'
        '<a href="https://example.com/" ping="https://tracker.example/ping" '
        'attributionsrc="https://tracker.example/register">Open</a>'
    ), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("unsafe URL attribute: background" in item for item in report["failures"])
    assert any("unsafe URL attribute: ping" in item for item in report["failures"])
    assert any("unsafe URL attribute: attributionsrc" in item for item in report["failures"])


def test_static_html_quality_allows_external_navigation_links(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_page('<a href="https://example.com/contact">Contact</a>'), encoding="utf-8")
    assert inspect_static_html(page)["passed"] is True


def test_static_html_quality_rejects_symlink_and_non_regular_artifacts(tmp_path):
    page = tmp_path / "real.html"
    page.write_text(_page('<a href="#contact">Contact</a>'), encoding="utf-8")
    link = tmp_path / "link.html"
    try:
        link.symlink_to(page)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not available on this platform")
    assert inspect_static_html(link)["passed"] is False
    assert inspect_static_html(tmp_path)["passed"] is False


def test_static_html_quality_rejects_fifo_without_blocking(tmp_path):
    import os
    import pytest

    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO is not supported on this platform")
    fifo = tmp_path / "artifact.html"
    os.mkfifo(fifo)
    assert inspect_static_html(fifo)["passed"] is False


def test_static_html_quality_rejects_legacy_css_properties_in_inline_styles(tmp_path):
    for index, style in enumerate(("behavior:none", "-moz-binding:none")):
        page = tmp_path / f"inline-style-{index}.html"
        page.write_text(_page(f'<div style="{style}"></div><a href="#end">Go</a>'), encoding="utf-8")
        report = inspect_static_html(page)
        assert report["passed"] is False
        assert any("unsafe inline CSS" in item for item in report["failures"])



@pytest.mark.parametrize("href", [
    "https://example.com:8443/contact",
    "https://localhost/contact",
    "https://printer.local/contact",
    "https://service.internal/contact",
    "https://127.0.0.1/contact",
    "https://10.0.0.8/contact",
    "https://192.168.1.1/contact",
    "https://169.254.1.2/contact",
    "https://[::1]/contact",
    "https://[fc00::1]/contact",
    "https://[fe80::1]/contact",
    "https://singlelabel/contact",
    "https://bad_label.example/contact",
    "https://127.0.0.01/contact",
])
def test_static_html_quality_rejects_non_public_or_non_default_https_destinations(tmp_path, href):
    page = tmp_path / "index.html"
    page.write_text(_page(f'<a href="{href}">Not public</a>'), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("unsafe URL" in item for item in report["failures"])


@pytest.mark.parametrize("href", [
    "https://example.com/contact",
    "https://example.com:443/contact",
    "https://www.example.co.uk/contact",
    "https://[2606:4700:4700::1111]/contact",
    "#contact",
])
def test_static_html_quality_accepts_public_https_and_local_anchors(tmp_path, href):
    page = tmp_path / "index.html"
    page.write_text(_page(f'<a href="{href}">Contact</a>'), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is True, report["failures"]


@pytest.mark.parametrize("href", [
    "https://example.com../contact", "https://bad_label.example.com/contact",
    "https://-bad.example.com/contact", "https://bad-.example.com/contact",
    "https://example.com.123/contact", "https://example..com/contact",
    "https://localhost.localdomain/contact", "https://db.localdomain/contact",
])
def test_static_html_quality_rejects_malformed_dns_labels(tmp_path, href):
    page = tmp_path / "index.html"
    page.write_text(_page(f'<a href="{href}">Not public</a>'), encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("unsafe URL" in item for item in report["failures"])
