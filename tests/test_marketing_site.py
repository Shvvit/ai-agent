from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PUBLIC_PAGES = {
    "index.html": "Home",
    "oferta.html": "Oferta",
    "realizacje.html": "Realizacje",
    "proces.html": "Jak pracujemy",
    "wycena.html": "Wycena i brief",
    "faq.html": "FAQ",
}
CLOUD_PAGES = {
    "cloud-index.html": "Home",
    "cloud-oferta.html": "Oferta",
    "cloud-realizacje.html": "Realizacje",
    "cloud-proces.html": "Jak pracujemy",
    "cloud-wycena.html": "Wycena i brief",
    "cloud-faq.html": "FAQ",
}

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids: set[str] = set()
        self.duplicate_ids: set[str] = set()
        self.links: list[str] = []
        self.tags: list[str] = []
        self.current_nav = 0

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        values = dict(attrs)
        if values.get("id"):
            if values["id"] in self.ids:
                self.duplicate_ids.add(values["id"])
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])

def inspect(path: Path):
    source = path.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(source)
    parser.close()
    return source, parser

def test_public_navigation_is_separate_pages_and_left_aligned():
    source, page = inspect(WEB / "index.html")
    for href in ("oferta.html", "realizacje.html", "proces.html", "wycena.html", "faq.html"):
        assert href in page.links
    assert "justify-content:flex-start" in source
    assert 'aria-current="page"' in source
    assert 'href="#uslugi"' not in source
    assert 'href="#realizacje"' not in source

def test_every_public_page_is_standalone_and_links_to_existing_pages():
    for filename in PUBLIC_PAGES:
        source, page = inspect(WEB / filename)
        assert '<html lang="en">' in source
        assert 'id="main-content"' in source
        assert page.duplicate_ids == set()
        assert 'class="navlinks"' in source
        assert 'class="mobile-panel"' in source
        assert 'aria-current="page"' in source
        assert "justify-content:flex-start" in source
        assert "padding-left:54px" in source
        assert "innerHTML" not in source
        assert "eval(" not in source
        for href in page.links:
            if href.endswith(".html") and not href.startswith(("http://", "https://")):
                assert (WEB / href).is_file(), (filename, href)

def test_cloud_pages_have_independent_navigation_and_cloud_actions():
    for filename in CLOUD_PAGES:
        source, page = inspect(WEB / filename)
        assert 'class="navlinks"' in source
        assert 'aria-current="page"' in source
        assert 'href="/panel/"' in source or filename != "cloud-index.html"
        assert "justify-content:flex-start" in source
        assert "padding-left:54px" in source
        for href in page.links:
            if href.endswith(".html") and not href.startswith(("http://", "https://")):
                assert (WEB / href).is_file(), (filename, href)

def test_public_brief_builder_is_only_on_its_own_page_and_is_local():
    source, _ = inspect(WEB / "wycena.html")
    assert 'id="brief-form"' in source
    assert 'new FormData(form)' in source
    assert 'new Blob(' in source
    assert 'URL.createObjectURL(blob)' in source
    assert 'link.download = "astra-project-brief.txt"' in source
    assert "does not upload your details" in source
    assert "Nothing is sent automatically" in source
    assert "binding quote" in source
    assert "fetch(" not in source
    assert "XMLHttpRequest" not in source
    home, _ = inspect(WEB / "index.html")
    assert 'id="brief-form"' not in home

def test_brief_controls_are_accessibly_labelled():
    source, _ = inspect(WEB / "wycena.html")
    controls = re.findall(r'<(?:input|select|textarea)\b[^>]*\bid="([^"]+)"', source)
    labels = set(re.findall(r'<label\b[^>]*\bfor="([^"]+)"', source))
    assert controls
    assert set(controls).issubset(labels)


def test_public_and_cloud_brief_can_prepare_an_email_inquiry_without_auto_sending():
    for filename in ("wycena.html", "cloud-wycena.html"):
        source, _ = inspect(WEB / filename)
        assert 'id="contact-name"' in source and 'name="contact_name"' in source
        assert 'id="contact-email"' in source and 'type="email"' in source
        assert 'id="email-inquiry"' in source
        assert 'mailto:platonkindrat@gmail.com' in source
        assert 'form.reportValidity()' in source
        assert 'window.location.href = mailto' in source
        assert "Review the prepared message" in source
        assert "press Send yourself" in source
        assert "fetch(" not in source
        assert "XMLHttpRequest" not in source
        assert "Etap" not in source and "Opis potrzeb" not in source

def test_mobile_navigation_is_keyboard_accessible_on_every_page():
    for filename in (*PUBLIC_PAGES, *CLOUD_PAGES):
        source, page = inspect(WEB / filename)
        assert 'class="menu-toggle"' in source
        assert 'aria-controls="mobile-navigation"' in source
        assert 'id="mobile-navigation"' in source
        assert 'event.key === "Escape"' in source
        assert 'class="skip-link" href="#main-content"' in source
        assert "main-content" in page.ids
        assert len(page.ids) == len(re.findall(r'\sid="([^"]+)"', source))

def test_all_pages_have_metadata_and_demo_disclosure_where_relevant():
    for filename in (*PUBLIC_PAGES, *CLOUD_PAGES):
        source, _ = inspect(WEB / filename)
        assert "<title>Astra" in source
        assert '<html lang="en">' in source
        assert "Przejdź do treści" not in source
        assert "Wycena i brief" not in source
        assert 'name="description"' in source
        assert 'property="og:title"' in source
        assert 'property="og:description"' in source
        assert 'name="theme-color"' in source
    for filename in ("realizacje.html", "cloud-realizacje.html"):
        source, _ = inspect(WEB / filename)
        assert "DEMO CONCEPT" in source
        assert "not projects delivered to clients" in source

def test_all_website_copy_is_english_without_mixed_polish_labels():
    polish_ui_strings = (
        "Przejdź do treści",
        "Wycena i brief",
        "Strony internetowe",
        "Aplikacje webowe",
        "Inteligentne automatyzacje",
        "Panel klienta",
        "Brief aktualny",
        "Start a project projektu",
        "Opisz firmę, odbiorców",
        "Astra. Wszystkie prawa zastrzeżone.",
    )
    for filename in (*PUBLIC_PAGES, *CLOUD_PAGES):
        source, _ = inspect(WEB / filename)
        assert '<html lang="en">' in source
        for phrase in polish_ui_strings:
            assert phrase not in source, (filename, phrase)
