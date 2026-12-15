from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse


_MAX_HTML_BYTES = 2 * 1024 * 1024
_FORBIDDEN_TAGS = {"script", "iframe", "object", "embed", "base"}


class _StaticHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: dict[str, int] = {}
        self.title_text: list[str] = []
        self.h1_text: list[str] = []
        self._capture: str | None = None
        self.failures: list[str] = []
        self.links = 0
        self.has_viewport = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        self.tags[tag] = self.tags.get(tag, 0) + 1
        values = {key.lower(): value for key, value in attrs}
        if tag in _FORBIDDEN_TAGS:
            self.failures.append(f"forbidden element: <{tag}>")
        for key in values:
            if key.lower().startswith("on"):
                self.failures.append(f"inline event handler: {key}")
        if tag == "meta" and (values.get("name") or "").lower() == "viewport":
            self.has_viewport = True
        if tag == "a":
            self.links += 1
            href = values.get("href")
            if not isinstance(href, str) or not href:
                self.failures.append("anchor without href")
            elif not (href.startswith("#") or self._safe_https(href)):
                self.failures.append("unsafe anchor destination")
        if tag == "title":
            self._capture = "title"
        elif tag == "h1":
            self._capture = "h1"

    @staticmethod
    def _safe_https(value: str) -> bool:
        try:
            parsed = urlparse(value)
            return (
                parsed.scheme.lower() == "https"
                and bool(parsed.hostname)
                and parsed.username is None
                and parsed.password is None
            )
        except ValueError:
            return False

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == self._capture:
            self._capture = None

    def handle_data(self, data: str) -> None:
        if self._capture == "title":
            self.title_text.append(data)
        elif self._capture == "h1":
            self.h1_text.append(data)


def inspect_static_html(path: str | Path) -> dict[str, object]:
    """Run deterministic safety and structure checks on a generated static HTML artifact."""
    target = Path(path)
    failures: list[str] = []
    passed: list[str] = []
    try:
        if not target.is_file():
            return {"passed": False, "passed_checks": [], "failures": ["artifact is missing"]}
        size = target.stat().st_size
        if size <= 0 or size > _MAX_HTML_BYTES:
            return {"passed": False, "passed_checks": [], "failures": ["artifact size is outside allowed bounds"]}
        raw = target.read_bytes()
        source = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return {"passed": False, "passed_checks": [], "failures": ["artifact cannot be read as UTF-8"]}
    if not source.lstrip().lower().startswith("<!doctype html>"):
        failures.append("missing HTML5 doctype")
    else:
        passed.append("HTML5 doctype")
    parser = _StaticHTMLInspector()
    try:
        parser.feed(source)
        parser.close()
    except Exception:
        failures.append("HTML parser rejected the document")
    required = ("html", "head", "body", "main", "h1", "title")
    for tag in required:
        if parser.tags.get(tag, 0) < 1:
            failures.append(f"missing <{tag}> element")
    if parser.tags.get("html") and parser.tags.get("head") and parser.tags.get("body") and parser.tags.get("main"):
        passed.append("document landmarks")
    if "".join(parser.title_text).strip() and "".join(parser.h1_text).strip():
        passed.append("non-empty title and primary heading")
    else:
        failures.append("title and primary heading must contain text")
    if parser.has_viewport:
        passed.append("responsive viewport metadata")
    else:
        failures.append("missing responsive viewport metadata")
    failures.extend(parser.failures)
    if parser.links:
        passed.append("links present")
    else:
        failures.append("no call-to-action or navigation links found")
    if not parser.failures:
        passed.append("no active-content or unsafe-link patterns detected")
    return {"passed": not failures, "passed_checks": passed, "failures": failures}
