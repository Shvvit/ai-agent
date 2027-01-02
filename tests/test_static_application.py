from __future__ import annotations

import hashlib
import json
import zipfile

import pytest

from business.pipeline import BusinessPipeline
from business.quality import inspect_static_html
from business.static_application import render_static_application, validate_application_spec


def _spec():
    return {
        "schema_version": 1,
        "language": "pl",
        "title": "Aplikacja testowa",
        "description": "Lokalna aplikacja demonstracyjna bez usług zewnętrznych.",
        "theme": "modern",
        "pages": [
            {
                "id": "start",
                "title": "Start",
                "intro": "Witamy w aplikacji.",
                "sections": [
                    {
                        "heading": "Co oferujemy",
                        "body": "Opis usługi <bezpiecznie escapowany>.",
                        "bullets": ["Pierwsza korzyść", "Druga korzyść"],
                    }
                ],
            },
            {"id": "about", "title": "O nas", "intro": "Informacje o projekcie.", "sections": []},
        ],
        "cta": {"label": "Kontakt", "href": "#contact"},
    }


def test_renderer_is_deterministic_and_manifest_is_integrity_linked():
    html_bytes, manifest_bytes = render_static_application(_spec())
    assert (html_bytes, manifest_bytes) == render_static_application(_spec())
    manifest = json.loads(manifest_bytes)
    assert manifest["html_bytes"] == len(html_bytes)
    assert manifest["html_sha256"] == hashlib.sha256(html_bytes).hexdigest()
    assert manifest["pages"] == [{"id": "start", "title": "Start"}, {"id": "about", "title": "O nas"}]


def test_renderer_escapes_content_and_generated_html_passes_static_qa(tmp_path):
    html_bytes, _ = render_static_application(_spec())
    assert b"&lt;bezpiecznie escapowany&gt;" in html_bytes
    page = tmp_path / "index.html"
    page.write_bytes(html_bytes)
    report = inspect_static_html(page)
    assert report["passed"] is True, report["failures"]


@pytest.mark.parametrize("mutate", [
    lambda spec: spec.update({"extra": "field"}),
    lambda spec: spec.update({"schema_version": True}),
    lambda spec: spec.update({"schema_version": 1.0}),
    lambda spec: spec.update({"language": "xx"}),
    lambda spec: spec.update({"theme": "remote-css"}),
    lambda spec: spec.update({"pages": []}),
    lambda spec: spec["pages"].append(spec["pages"][0]),
    lambda spec: spec["pages"][0].update({"id": "../escape"}),
    lambda spec: spec["pages"][0].update({"id": "top"}),
    lambda spec: spec["pages"].append({"id": "start-title", "title": "Kolizja", "intro": "Intro", "sections": []}),
    lambda spec: spec["cta"].update({"href": "javascript:alert(1)"}),
    lambda spec: spec["cta"].update({"href": "#missing"}),
    lambda spec: spec["cta"].update({"href": "https://localhost/contact"}),
    lambda spec: spec["cta"].update({"href": "https://127.0.0.1/contact"}),
    lambda spec: spec["cta"].update({"href": "https://192.168.1.10/contact"}),
    lambda spec: spec["cta"].update({"href": "https://[::1]/contact"}),
    lambda spec: spec["cta"].update({"href": "https://admin.internal/contact"}),
    lambda spec: spec["cta"].update({"href": "https://example.com:8443/contact"}),
    lambda spec: spec["cta"].update({"href": "https://example.com../contact"}),
    lambda spec: spec["cta"].update({"href": "https://example.com.123/contact"}),
    lambda spec: spec["cta"].update({"href": "https://bad_label.example/contact"}),
    lambda spec: spec["cta"].update({"href": "https://localhost.localdomain/contact"}),
    lambda spec: spec["pages"][0].update({"title": "\ud800"}),
])
def test_validator_rejects_adversarial_manifest(mutate):
    spec = _spec()
    mutate(spec)
    with pytest.raises((TypeError, ValueError)):
        validate_application_spec(spec)


def test_validator_enforces_page_and_text_limits():
    spec = _spec()
    spec["pages"][0]["intro"] = "x" * 1201
    with pytest.raises(ValueError):
        validate_application_spec(spec)
    spec = _spec()
    spec["pages"] = [
        {"id": f"page-{i}", "title": "Page", "intro": "Intro", "sections": []}
        for i in range(9)
    ]
    with pytest.raises(ValueError):
        validate_application_spec(spec)


def test_pipeline_generates_application_and_integrity_checked_zip_v2(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    product_id = business.create_product("Aplikacja demo", "Test kompletnego lokalnego procesu.")
    assert business.advance_product(product_id) == "scoped"
    assert business.advance_product(product_id) == "building"
    artifact = business.build_static_application(product_id, _spec())
    page = workspace / artifact
    assert page.is_file()
    assert inspect_static_html(page)["passed"] is True
    manifest_path = workspace / "products" / product_id / "assets" / "application-manifest.json"
    assert manifest_path.is_file()
    assert json.loads(manifest_path.read_bytes())["html_sha256"] == hashlib.sha256(page.read_bytes()).hexdigest()
    assert business.advance_product(product_id, qa_notes="Zakres aplikacji sprawdzony.") == "qa"
    assert business.advance_product(product_id, qa_notes="Automatyczne QA zaliczone.") == "ready"
    package_path = business.create_delivery_package_v2(product_id)
    verification = business.verify_delivery_package_v2(product_id)
    assert verification["passed"] is True
    assert "assets/application-manifest.json" in verification["entries"]
    with zipfile.ZipFile(workspace / package_path) as archive:
        assert archive.read("index.html") == page.read_bytes()
        assert "manifest.json" in archive.namelist()


def test_pipeline_requires_building_state_and_existing_product(tmp_path):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    product_id = business.create_product("Aplikacja", "Opis")
    with pytest.raises(ValueError):
        business.build_static_application(product_id, _spec())
    with pytest.raises(KeyError):
        business.build_static_application("00000000-0000-0000-0000-000000000000", _spec())

def test_validator_accepts_public_https_host_on_default_port():
    spec = _spec()
    spec["cta"]["href"] = "https://example.com:443/contact"
    assert validate_application_spec(spec)["cta"]["href"] == "https://example.com:443/contact"


def test_validator_accepts_globally_routable_ipv6_cta():
    spec = _spec()
    spec["cta"]["href"] = "https://[2606:4700:4700::1111]/contact"
    assert validate_application_spec(spec)["cta"]["href"] == "https://[2606:4700:4700::1111]/contact"

