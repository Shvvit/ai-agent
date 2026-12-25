from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1] / "web"
DEMO = ROOT / "demo-firma.html"
DEMO_PL = ROOT / "demo-firma-pl.html"
PORTFOLIO = ROOT / "realizacje.html"


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.duplicates = set()
        self.images_without_alt = 0
        self.unsafe = []
        self.external_assets = []
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "img" and "alt" not in values:
            self.images_without_alt += 1
        value = values.get("id")
        if value:
            if value in self.ids:
                self.duplicates.add(value)
            self.ids.append(value)
        for key, value in attrs:
            if key.lower().startswith("on"):
                self.unsafe.append(key)
            if key.lower() in {"href", "src"} and value:
                parsed = urlparse(value.strip())
                if parsed.scheme in {"javascript", "data", "vbscript"}:
                    self.unsafe.append(key + "=" + value)
                if key.lower() == "src" and parsed.scheme in {"http", "https"}:
                    self.external_assets.append(value)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def test_local_service_demo_is_safe_responsive_and_disclosed():
    html = DEMO.read_text(encoding="utf-8")
    audit = Audit()
    audit.feed(html)
    audit.close()
    assert '<html lang="en">' in html
    assert audit.title.strip()
    assert '<meta charset="utf-8">' in html.lower()
    assert 'name="viewport"' in html.lower()
    assert audit.duplicates == set()
    assert audit.images_without_alt == 0
    assert audit.unsafe == []
    assert audit.external_assets == []
    assert "Northline Home is fictional" in html
    assert "Portfolio concept only" in html
    assert "prefers-reduced-motion" in html
    assert "grid-template-columns" in html


def test_demo_is_linked_from_portfolio_as_a_concept():
    html = PORTFOLIO.read_text(encoding="utf-8")
    assert 'href="demo-firma-pl.html"' in html
    assert "DEMO CONCEPT / 04" in html
    assert "fictional" in html.lower()


def test_polish_demo_is_safe_responsive_and_disclosed():
    html = DEMO_PL.read_text(encoding="utf-8")
    audit = Audit()
    audit.feed(html)
    audit.close()
    assert '<html lang="pl">' in html
    assert audit.title.strip()
    assert '<meta charset="utf-8">' in html.lower()
    assert 'name="viewport"' in html.lower()
    assert audit.duplicates == set()
    assert audit.images_without_alt == 0
    assert audit.unsafe == []
    assert audit.external_assets == []
    assert "Northline Home to fikcyjna marka" in html
    assert "prefers-reduced-motion" in html
    assert "grid-template-columns" in html
    assert 'href="demo-firma.html"' in html


def test_portfolio_links_to_polish_demo():
    html = PORTFOLIO.read_text(encoding="utf-8")
    assert 'href="demo-firma-pl.html"' in html


def test_english_demo_links_to_polish_version():
    html = DEMO.read_text(encoding="utf-8")
    assert 'href="demo-firma-pl.html"' in html
