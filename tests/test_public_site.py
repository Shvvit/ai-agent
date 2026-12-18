from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1] / "web"
SITE = ROOT / "index.html"
BRIEF = ROOT / "wycena.html"

class SiteAuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.duplicate_ids: set[str] = set()
        self.title_text = ""
        self.in_title = False
        self.lang = ""
        self.forms = 0
        self.scripts = 0
        self.unsafe_attributes: list[str] = []
        self.external_assets: list[str] = []
        self.images_without_alt = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "html":
            self.lang = values.get("lang", "") or ""
        if tag == "title":
            self.in_title = True
        if tag == "form":
            self.forms += 1
        if tag == "script":
            self.scripts += 1
        if tag == "img" and "alt" not in values:
            self.images_without_alt += 1
        element_id = values.get("id")
        if element_id:
            if element_id in self.ids:
                self.duplicate_ids.add(element_id)
            self.ids.append(element_id)
        for name, value in attrs:
            if name.lower().startswith("on"):
                self.unsafe_attributes.append(name)
            if name.lower() in {"src", "href"} and value:
                parsed = urlparse(value.strip())
                if parsed.scheme in {"javascript", "data", "vbscript"}:
                    self.unsafe_attributes.append(f"{name}={value}")
                if name.lower() == "src" and parsed.scheme in {"http", "https"}:
                    self.external_assets.append(value)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_text += data

def test_public_home_is_a_lightweight_entry_page():
    html = SITE.read_text(encoding="utf-8")
    parser = SiteAuditParser()
    parser.feed(html)
    parser.close()
    assert parser.lang == "en"
    assert parser.title_text.strip()
    assert '<meta charset="utf-8">' in html.lower()
    assert 'name="viewport"' in html.lower()
    assert parser.duplicate_ids == set()
    assert parser.images_without_alt == 0
    assert parser.forms == 0
    assert parser.scripts == 2
    assert 'padding-left:54px' in html
    assert parser.unsafe_attributes == []
    assert parser.external_assets == []
    assert 'id="brief-form"' not in html
    assert 'href="oferta.html"' in html
    assert 'href="wycena.html"' in html

def test_brief_page_keeps_local_download_and_email_client_privacy_boundaries():
    html = BRIEF.read_text(encoding="utf-8")
    assert 'id="brief-form"' in html
    assert "Download brief" in html
    assert 'id="email-inquiry"' in html
    assert 'mailto:platonkindrat@gmail.com' in html
    assert 'id="contact-name"' in html and 'required' in html
    assert 'id="contact-email"' in html and 'type="email"' in html
    assert "press Send yourself" in html
    assert "does not upload your details" in html
    assert "binding quote" in html
    assert "new FormData(form)" in html
    assert "URL.createObjectURL(blob)" in html
    assert "window.location.href = mailto" in html
    assert "fetch(" not in html
    assert "XMLHttpRequest" not in html
