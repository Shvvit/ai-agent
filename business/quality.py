from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import ipaddress
import os
import re
import stat
from urllib.parse import urlparse


_MAX_HTML_BYTES = 2 * 1024 * 1024
_FORBIDDEN_TAGS = {"script", "iframe", "object", "embed", "base", "applet", "foreignobject", "form", "input", "button"}
_URL_ATTRIBUTES = {"href", "src", "action", "formaction", "xlink:href", "poster", "background", "ping", "attributionsrc"}
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

def _contains_unsafe_css(value: str) -> bool:
    """Fail closed on active CSS after removing comments that can split tokens."""
    if "\\" in value:
        return True
    uncommented = re.sub(r"/\*.*?\*/", "", value, flags=re.DOTALL)
    if "/*" in uncommented or "*/" in uncommented:
        return True
    lowered = "".join(uncommented.lower().split())
    return (
        "url(" in lowered
        or "@import" in lowered
        or "expression(" in lowered
        or "-moz-binding" in lowered
        or re.search(r"(?:^|[;{])behavior\s*:", lowered) is not None
    )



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
        self.has_charset = False
        self.has_language = False
        self.ids: set[str] = set()
        self.heading_levels: list[int] = []
        self._in_style = False
        self._stack: list[str] = []

    @staticmethod
    def _safe_url(value: str, *, allow_anchor: bool = False) -> bool:
        if not value or any(ord(char) < 32 for char in value):
            return False
        try:
            parsed = urlparse(value.strip())
            _ = parsed.port
            if "\\" in value or any(char.isspace() for char in value):
                return False
            if allow_anchor and parsed.scheme == "" and parsed.netloc == "" and value.startswith("#"):
                return True
            if parsed.scheme.lower() != "https" or parsed.username is not None or parsed.password is not None:
                return False
            if parsed.port not in (None, 443) or not parsed.hostname:
                return False
            raw_hostname = parsed.hostname.lower()
            if raw_hostname.endswith(".."):
                return False
            hostname = raw_hostname[:-1] if raw_hostname.endswith(".") else raw_hostname
            try:
                ascii_hostname = hostname.encode("idna").decode("ascii").lower()
            except UnicodeError:
                return False
            labels = ascii_hostname.split(".")
            local_name = (
                ascii_hostname in {"localhost", "localhost.localdomain"}
                or ascii_hostname.endswith((".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa"))
            )
            try:
                address = ipaddress.ip_address(ascii_hostname)
            except ValueError:
                address = None
            valid_dns_name = (
                0 < len(ascii_hostname) <= 253
                and len(labels) >= 2
                and not all(label.isdigit() for label in labels)
                and all(
                    0 < len(label) <= 63
                    and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels
                )
                and re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63}", labels[-1])
            )
            public_host = (
                (valid_dns_name and address is None and not local_name)
                or (address is not None and address.is_global)
            )
            return public_host
        except ValueError:
            return False

    def _inspect_attrs(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values: dict[str, str | None] = {}
        for key, value in attrs:
            normalized = key.lower()
            if normalized in values:
                self.failures.append(f"duplicate attribute: {normalized}")
            values[normalized] = value
            if normalized == "srcdoc":
                self.failures.append("embedded srcdoc content is not allowed")
            if normalized.startswith("on"):
                self.failures.append(f"inline event handler: {normalized}")
            if normalized == "srcset":
                self.failures.append("srcset is not allowed in static release artifacts")
            if normalized in _URL_ATTRIBUTES:
                allow_anchor = tag == "a" and normalized == "href"
                if not allow_anchor:
                    self.failures.append(f"unsafe URL attribute: {normalized} (external resource, reporting endpoint, or form action is not allowed)")
                elif not isinstance(value, str) or not self._safe_url(value, allow_anchor=True):
                    self.failures.append(f"unsafe URL attribute: {normalized}")
            if normalized == "style" and isinstance(value, str) and _contains_unsafe_css(value):
                self.failures.append("unsafe inline CSS URL or expression")
        if tag == "meta":
            name = (values.get("name") or "").lower()
            equiv = (values.get("http-equiv") or "").lower()
            if name == "viewport":
                viewport = (values.get("content") or "").lower().replace(" ", "")
                if "width=device-width" in viewport:
                    self.has_viewport = True
                else:
                    self.failures.append("viewport metadata must set width=device-width")
            if equiv == "refresh":
                self.failures.append("meta refresh is not allowed")
            if isinstance(values.get("charset"), str) and values["charset"].lower() == "utf-8":
                self.has_charset = True
            elif values.get("charset"):
                self.failures.append("document charset must be UTF-8")
        if tag == "html" and isinstance(values.get("lang"), str) and values["lang"].strip():
            self.has_language = True
        identifier = values.get("id")
        if isinstance(identifier, str) and identifier:
            if identifier in self.ids:
                self.failures.append("duplicate element id")
            self.ids.add(identifier)
        if tag == "img":
            if not isinstance(values.get("alt"), str):
                self.failures.append("image is missing alt text")
            self.failures.append("image elements are not supported in self-contained release artifacts")
        if tag == "a":
            self.links += 1
            if (values.get("target") or "").lower() == "_blank":
                rel = set((values.get("rel") or "").lower().split())
                if not {"noopener", "noreferrer"}.issubset(rel):
                    self.failures.append("target=_blank requires rel=noopener noreferrer")
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading_levels.append(int(tag[1]))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        self.tags[tag] = self.tags.get(tag, 0) + 1
        if tag in _FORBIDDEN_TAGS:
            self.failures.append(f"forbidden element: <{tag}>")
        if tag not in _VOID_TAGS:
            self._stack.append(tag)
        self._inspect_attrs(tag, attrs)
        if tag == "style":
            self._in_style = True
        if tag == "title":
            self._capture = "title"
        elif tag == "h1":
            self._capture = "h1"

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized = tag.lower()
        if normalized not in _VOID_TAGS:
            self.failures.append(f"self-closing non-void element: <{normalized}/>")
            self.handle_starttag(normalized, attrs)
            return
        self.handle_starttag(normalized, attrs)

    def handle_endtag(self, tag: str) -> None:
        normalized = tag.lower()
        if normalized in _VOID_TAGS:
            self.failures.append(f"void element has closing tag: </{normalized}>")
        elif not self._stack or self._stack[-1] != normalized:
            self.failures.append(f"unbalanced HTML closing tag: </{normalized}>")
        else:
            self._stack.pop()
        if normalized == self._capture:
            self._capture = None
        if normalized == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style and _contains_unsafe_css(data):
            self.failures.append("unsafe CSS in style element")
        if self._capture == "title":
            self.title_text.append(data)
        elif self._capture == "h1":
            self.h1_text.append(data)


def inspect_static_html(path: str | Path) -> dict[str, object]:
    """Run bounded deterministic structure, accessibility and active-content checks."""
    failures: list[str] = []
    passed: list[str] = []
    try:
        target = Path(path)
        if target.is_symlink():
            return {"passed": False, "passed_checks": [], "failures": ["artifact must not be a symbolic link"]}
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open(target, flags)
        with os.fdopen(descriptor, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                return {"passed": False, "passed_checks": [], "failures": ["artifact must be a regular file"]}
            if metadata.st_size <= 0 or metadata.st_size > _MAX_HTML_BYTES:
                return {"passed": False, "passed_checks": [], "failures": ["artifact size is outside allowed bounds"]}
            raw = stream.read(_MAX_HTML_BYTES + 1)
            if len(raw) != metadata.st_size or len(raw) > _MAX_HTML_BYTES:
                return {"passed": False, "passed_checks": [], "failures": ["artifact changed while being inspected"]}
        source = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError, TypeError, ValueError):
        return {"passed": False, "passed_checks": [], "failures": ["artifact cannot be read as a bounded UTF-8 regular file"]}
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
    for tag in ("html", "head", "body", "main", "h1", "title"):
        count = parser.tags.get(tag, 0)
        if count < 1:
            failures.append(f"missing <{tag}> element")
        elif count > 1:
            failures.append(f"multiple <{tag}> elements")
    if parser._stack:
        failures.append("unclosed HTML elements: " + ", ".join(parser._stack[-8:]))
    if all(parser.tags.get(tag, 0) for tag in ("html", "head", "body", "main")):
        passed.append("document landmarks")
    if "".join(parser.title_text).strip() and "".join(parser.h1_text).strip():
        passed.append("non-empty title and primary heading")
    else:
        failures.append("title and primary heading must contain text")
    if parser.has_viewport:
        passed.append("responsive viewport metadata")
    else:
        failures.append("missing responsive viewport metadata")
    if parser.has_charset:
        passed.append("character encoding metadata")
    else:
        failures.append("missing character encoding metadata")
    if parser.has_language:
        passed.append("document language")
    else:
        failures.append("missing document language")
    if parser.heading_levels and parser.heading_levels[0] != 1:
        failures.append("heading hierarchy must start with h1")
    if any(right - left > 1 for left, right in zip(parser.heading_levels, parser.heading_levels[1:])):
        failures.append("heading hierarchy skips a level")
    if parser.links:
        passed.append("links present")
    else:
        failures.append("no call-to-action or navigation links found")
    failures.extend(parser.failures)
    if not parser.failures:
        passed.append("no active-content or unsafe URL patterns detected")
    return {"passed": not failures, "passed_checks": passed, "failures": failures}
