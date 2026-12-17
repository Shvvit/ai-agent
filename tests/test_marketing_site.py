from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "web" / "index.html"
CLOUD = ROOT / "web" / "cloud-index.html"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.tags: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        values = dict(attrs)
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])


def inspect(path: Path) -> tuple[str, PageParser]:
    source = path.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(source)
    parser.close()
    return source, parser


def test_public_marketing_site_has_complete_responsive_sales_sections():
    source, page = inspect(PUBLIC)
    for section in ("uslugi", "realizacje", "proces", "wycena", "faq"):
        assert f'id="{section}"' in source
        assert f"#{section}" in source
    assert '<html lang="pl">' in source
    assert 'name="viewport"' in source
    assert "@media(max-width:620px)" in source
    assert "prefers-reduced-motion" in source
    assert "DEMO CONCEPT" in source
    assert "nie projekty wykonane dla klientów" in source
    assert "innerHTML" not in source
    assert "eval(" not in source
    assert len(page.ids) == len(re.findall(r'\sid="([^"]+)"', source))


def test_public_brief_builder_is_local_and_does_not_claim_to_submit_orders():
    source, _ = inspect(PUBLIC)
    assert 'id="brief-form"' in source
    assert 'new FormData(form)' in source
    assert 'new Blob(' in source
    assert 'URL.createObjectURL(blob)' in source
    assert 'link.download = "astra-brief-projektowy.txt"' in source
    assert "nie wysyła danych na serwer" in source
    assert "nie jest wiążącą wyceną" in source
    assert "textContent" in source
    assert "fetch(" not in source
    assert "XMLHttpRequest" not in source


def test_public_navigation_anchors_resolve_and_has_no_backend_only_routes():
    _, page = inspect(PUBLIC)
    for href in page.links:
        if href.startswith("#") and len(href) > 1:
            assert href[1:] in page.ids, href
        assert href not in ("/panel/", "/zamowienie/")


def test_cloud_marketing_site_exposes_real_cloud_order_and_panel_routes():
    source, page = inspect(CLOUD)
    assert 'href="/zamowienie/"' in source
    assert 'href="/panel/"' in source
    assert "Panel klienta" in source
    assert "DEMO CONCEPT" in source
    for href in page.links:
        if href.startswith("#"):
            assert href[1:] in page.ids, href
