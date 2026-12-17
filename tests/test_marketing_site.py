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
    source, page = inspect(PUBLIC)
    assert '<a class="navcta" href="#wycena">Przygotuj brief' in source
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


def test_public_brief_controls_have_accessible_labels_and_privacy_boundaries():
    source, _ = inspect(PUBLIC)
    controls = re.findall(r'<(?:input|select|textarea)\b[^>]*\bid="([^"]+)"', source)
    labels = set(re.findall(r'<label\b[^>]*\bfor="([^"]+)"', source))
    assert controls
    assert set(controls).issubset(labels)
    assert 'autocomplete=' not in source or 'name=' in source
    assert 'target="_blank"' not in source
    assert 'action=' not in source
    assert 'method=' not in source
    assert 'rel="noopener' not in source or 'target="_blank"' not in source


def test_mobile_navigation_is_keyboard_accessible_and_has_valid_destinations():
    for path in (PUBLIC, CLOUD):
        source, page = inspect(path)
        assert 'class="menu-toggle"' in source
        assert 'aria-controls="mobile-navigation"' in source
        assert 'id="mobile-navigation"' in source
        assert 'event.key === "Escape"' in source
        assert 'class="skip-link" href="#main-content"' in source
        assert "main-content" in page.ids
        assert len(page.ids) == len(re.findall(r'\sid="([^"]+)"', source))


def test_both_site_variants_include_search_and_social_metadata():
    for path in (PUBLIC, CLOUD):
        source, _ = inspect(path)
        assert '<title>Astra' in source
        assert 'name="description"' in source
        assert 'property="og:title"' in source
        assert 'property="og:description"' in source
        assert 'name="theme-color"' in source


def test_both_site_variants_have_clear_agency_navigation_offer_and_pricing_explanation():
    for path in (PUBLIC, CLOUD):
        source, page = inspect(path)
        assert '<a href="#uslugi">Oferta</a>' in source
        assert '<a href="#proces">Jak pracujemy</a>' in source
        assert '<a href="#wycena">Wycena i brief</a>' in source
        assert "pricing-grid" in source
        assert "Co budujemy?" in source
        assert "Jak ma działać?" in source
        assert "Co po uruchomieniu?" in source
        assert source.count("<li>") >= 9
        assert "Przygotuj brief projektu" in source
        assert "cena zależy" in source.lower() or "koszt zależy" in source.lower()
        for href in page.links:
            if href.startswith("#") and len(href) > 1:
                assert href[1:] in page.ids, href


def test_both_site_variants_include_visual_polish_and_reduced_motion_support():
    for path in (PUBLIC, CLOUD):
        source, _ = inspect(path)
        assert "Visual refinement: quieter contrast" in source
        assert "box-shadow:0 36px 100px" in source
        assert ".service:hover,.work:hover" in source
        assert "::selection" in source
        assert "@media(prefers-reduced-motion:reduce)" in source
