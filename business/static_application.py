"""Deterministic offline static application generator with a bounded JSON contract."""
from __future__ import annotations

import hashlib
import html
import ipaddress
import json
import re
from collections.abc import Mapping
from urllib.parse import urlparse

MAX_SPEC_BYTES = 64 * 1024
MAX_HTML_BYTES = 2 * 1024 * 1024
THEMES = {
    "modern": ("#f4f6fb", "#ffffff", "#5145cd", "#172033"),
    "elegant": ("#f3eee7", "#fffaf3", "#8a6741", "#30261f"),
    "bold": ("#111827", "#1f2937", "#8a5a00", "#f9fafb"),
    "friendly": ("#effaf6", "#ffffff", "#0f6b58", "#15332d"),
}
_ID = re.compile(r"^[a-z][a-z0-9-]{0,39}$")


def _text(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field} musi być tekstem.")
    value = value.strip()
    if not value or len(value) > limit:
        raise ValueError(f"{field} jest puste lub przekracza limit {limit} znaków.")
    if any((ord(c) < 32 and c not in "\n\t") or ord(c) == 127 for c in value):
        raise ValueError(f"{field} zawiera znaki sterujące.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{field} zawiera nieprawidłowe Unicode.") from exc
    return value


def validate_application_spec(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise TypeError("Manifest aplikacji musi być obiektem.")
    required = {"schema_version", "language", "title", "description", "theme", "pages", "cta"}
    if set(value) != required:
        raise ValueError("Manifest aplikacji ma nieprawidłowy zestaw pól.")
    version = value["schema_version"]
    if type(version) is not int or version != 1:
        raise ValueError("Nieobsługiwana wersja manifestu.")
    language = _text(value["language"], "language", 2)
    if language not in {"pl", "en"}:
        raise ValueError("Obsługiwane języki to pl i en.")
    title = _text(value["title"], "title", 120)
    description = _text(value["description"], "description", 500)
    theme = _text(value["theme"], "theme", 16)
    if theme not in THEMES:
        raise ValueError("Nieznany motyw.")
    raw_pages = value["pages"]
    if not isinstance(raw_pages, list) or not 1 <= len(raw_pages) <= 8:
        raise ValueError("Aplikacja musi mieć od 1 do 8 widoków.")
    pages = []
    ids = {"contact", "top", "app-title"}
    for index, page in enumerate(raw_pages):
        if not isinstance(page, Mapping) or set(page) != {"id", "title", "intro", "sections"}:
            raise ValueError(f"Nieprawidłowa definicja widoku {index + 1}.")
        page_id = _text(page["id"], "page.id", 40)
        if not _ID.fullmatch(page_id) or page_id in ids:
            raise ValueError("Identyfikator widoku jest nieprawidłowy lub powtórzony.")
        ids.add(page_id)
        sections_raw = page["sections"]
        if not isinstance(sections_raw, list) or len(sections_raw) > 12:
            raise ValueError("Widok może zawierać maksymalnie 12 sekcji.")
        sections = []
        for section in sections_raw:
            if not isinstance(section, Mapping) or set(section) != {"heading", "body", "bullets"}:
                raise ValueError("Nieprawidłowa definicja sekcji.")
            bullets_raw = section["bullets"]
            if not isinstance(bullets_raw, list) or len(bullets_raw) > 8:
                raise ValueError("Sekcja może zawierać maksymalnie 8 punktów.")
            sections.append({
                "heading": _text(section["heading"], "section.heading", 120),
                "body": _text(section["body"], "section.body", 2000),
                "bullets": [_text(item, "section.bullets[]", 180) for item in bullets_raw],
            })
        pages.append({
            "id": page_id,
            "title": _text(page["title"], "page.title", 100),
            "intro": _text(page["intro"], "page.intro", 1200),
            "sections": sections,
        })
    generated_heading_ids = {page["id"] + "-title" for page in pages}
    if ids.intersection(generated_heading_ids):
        raise ValueError("Identyfikatory widoków kolidują z identyfikatorami nagłówków.")
    cta = value["cta"]
    if not isinstance(cta, Mapping) or set(cta) != {"label", "href"}:
        raise ValueError("CTA musi zawierać pola label i href.")
    label = _text(cta["label"], "cta.label", 80)
    href = _text(cta["href"], "cta.href", 2048)
    if href != href.strip() or "\\" in href or any(ord(c) < 33 or c.isspace() for c in href):
        raise ValueError("CTA zawiera niedozwolone znaki.")
    try:
        parsed = urlparse(href)
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("Nieprawidłowy adres CTA.") from exc
    anchor = parsed.scheme == "" and not parsed.netloc and href.startswith("#") and href[1:] in ids
    raw_hostname = parsed.hostname.lower() if parsed.hostname else ""
    if raw_hostname.endswith("..") or "%" in raw_hostname:
        hostname = ""
    else:
        hostname = raw_hostname[:-1] if raw_hostname.endswith(".") else raw_hostname
    try:
        ascii_hostname = hostname.encode("idna").decode("ascii").lower()
        port = parsed.port
    except (UnicodeError, ValueError):
        raise ValueError("Nieprawidłowy adres CTA.") from None
    labels = ascii_hostname.split(".")
    valid_dns_name = (
        0 < len(ascii_hostname) <= 253
        and len(labels) >= 2
        and all(
            0 < len(label) <= 63
            and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        )
        and re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63}", labels[-1])
    )
    local_name = (
        ascii_hostname in {"localhost", "localhost.localdomain"}
        or ascii_hostname.endswith((".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa"))
    )
    try:
        ip_address = ipaddress.ip_address(ascii_hostname)
    except ValueError:
        ip_address = None
    public_host = (
        (valid_dns_name and ip_address is None and not local_name)
        or (ip_address is not None and ip_address.is_global)
    )
    https = (
        parsed.scheme.lower() == "https"
        and public_host
        and parsed.username is None
        and parsed.password is None
        and port in (None, 443)
    )
    if not (anchor or https):
        raise ValueError("CTA może wskazywać wyłącznie istniejącą kotwicę lub adres HTTPS.")
    result = {
        "schema_version": 1, "language": language, "title": title,
        "description": description, "theme": theme, "pages": pages,
        "cta": {"label": label, "href": href},
    }
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_SPEC_BYTES:
        raise ValueError("Manifest przekracza limit 64 KiB.")
    return result


def render_static_application(specification: object) -> tuple[bytes, bytes]:
    """Return deterministic HTML and a SHA-256-linked application manifest."""
    spec = validate_application_spec(specification)
    background, surface, accent, foreground = THEMES[str(spec["theme"])]
    pages = spec["pages"]
    nav = "".join(
        f'<a href="#{html.escape(str(p["id"]), quote=True)}">{html.escape(str(p["title"]))}</a>'
        for p in pages
    )
    rendered = []
    for page in pages:
        sections = []
        for section in page["sections"]:
            bullets = section["bullets"]
            list_html = "<ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in bullets) + "</ul>" if bullets else ""
            sections.append(
                '<section class="card">'
                f'<h3>{html.escape(str(section["heading"]))}</h3>'
                f'<p>{html.escape(str(section["body"]))}</p>{list_html}</section>'
            )
        page_id = html.escape(str(page["id"]), quote=True)
        rendered.append(
            f'<section class="page" id="{page_id}" aria-labelledby="{page_id}-title">'
            f'<h2 id="{page_id}-title">{html.escape(str(page["title"]))}</h2>'
            f'<p>{html.escape(str(page["intro"]))}</p>{"".join(sections)}</section>'
        )
    cta = spec["cta"]
    document = f"""<!doctype html>
<html lang="{html.escape(str(spec["language"]), quote=True)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{html.escape(str(spec["description"]), quote=True)}">
<meta name="theme-color" content="{background}">
<title>{html.escape(str(spec["title"]))}</title>
<style>
:root{{--page:{background};--surface:{surface};--accent:{accent};--text:{foreground};}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--page);color:var(--text);font:16px/1.65 system-ui,sans-serif}}
header,main,footer{{width:min(1080px,calc(100% - 40px));margin-inline:auto}}
header{{padding:28px 0;display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap}}
nav{{display:flex;gap:16px;flex-wrap:wrap}} nav a{{color:inherit;font-weight:650;text-decoration:none}}
a:focus-visible{{outline:3px solid var(--text);outline-offset:4px}}
main{{padding:clamp(36px,8vw,88px) 0}} .hero{{padding:clamp(28px,6vw,64px);background:var(--surface);border-radius:24px;margin-bottom:24px}}
h1{{font-size:clamp(2.4rem,7vw,5rem);line-height:1.04;margin:0 0 16px}} h2{{font-size:clamp(1.7rem,4vw,2.5rem)}}
.page{{padding:28px 0;scroll-margin-top:24px}} .card{{padding:22px;margin:16px 0;background:var(--surface);border-radius:16px}}
.card h3{{margin:0 0 8px}} .card p{{margin:0}} .cta{{display:inline-block;margin-top:18px;padding:13px 22px;border-radius:999px;background:var(--accent);color:#fff;text-decoration:none;font-weight:750}}
footer{{padding:28px 0 48px}} @media(max-width:600px){{header,main,footer{{width:calc(100% - 28px)}}}}
@media(prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}}}
</style>
</head>
<body>
<header><strong>{html.escape(str(spec["title"]))}</strong><nav aria-label="Main navigation">{nav}</nav></header>
<main><section class="hero" aria-labelledby="app-title"><h1 id="app-title">{html.escape(str(spec["title"]))}</h1>
<p>{html.escape(str(spec["description"]))}</p><a class="cta" href="{html.escape(str(cta["href"]), quote=True)}">{html.escape(str(cta["label"]))}</a></section>
{"".join(rendered)}</main>
<footer id="contact"><p>Contact details must be confirmed before publication.</p></footer>
</body></html>
"""
    html_bytes = document.encode("utf-8")
    if len(html_bytes) > MAX_HTML_BYTES:
        raise ValueError("Wygenerowana aplikacja przekracza limit 2 MiB.")
    manifest = {
        "schema_version": 1,
        "generator_version": "1.0",
        "language": spec["language"],
        "theme": spec["theme"],
        "pages": [{"id": p["id"], "title": p["title"]} for p in pages],
        "html_bytes": len(html_bytes),
        "html_sha256": hashlib.sha256(html_bytes).hexdigest(),
        "spec_sha256": hashlib.sha256(json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    return html_bytes, manifest_bytes
