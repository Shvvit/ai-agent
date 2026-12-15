from business.quality import inspect_static_html


def test_static_html_quality_accepts_generated_safe_page(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(
        '<!doctype html><html><head><title>Example</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '</head><body><main><h1>Example</h1><a href="#contact">Contact</a>'
        '</main></body></html>',
        encoding="utf-8",
    )
    report = inspect_static_html(page)
    assert report["passed"] is True
    assert not report["failures"]


def test_static_html_quality_rejects_active_content_and_unsafe_links(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(
        '<!doctype html><html><head><title>x</title>'
        '<meta name="viewport" content="width=device-width"></head>'
        '<body><main><h1>x</h1><script>alert(1)</script>'
        '<a href="javascript:alert(1)" onclick="run()">bad</a>'
        '</main></body></html>',
        encoding="utf-8",
    )
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("forbidden element" in item for item in report["failures"])
    assert any("unsafe anchor" in item for item in report["failures"])
    assert any("inline event" in item for item in report["failures"])


def test_static_html_quality_rejects_missing_semantics(tmp_path):
    page = tmp_path / "index.html"
    page.write_text("<html><body>plain text</body></html>", encoding="utf-8")
    report = inspect_static_html(page)
    assert report["passed"] is False
    assert any("missing <main>" in item for item in report["failures"])
    assert any("viewport" in item for item in report["failures"])


def test_static_html_quality_rejects_oversized_and_invalid_utf8(tmp_path):
    page = tmp_path / "index.html"
    page.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
    assert inspect_static_html(page)["passed"] is False
    page.write_bytes(bytes([255]))
    assert inspect_static_html(page)["passed"] is False


def test_product_cannot_become_ready_with_manual_notes_only(tmp_path):
    from business.pipeline import BusinessPipeline
    import pytest

    workspace = tmp_path / "workspace"
    pipeline = BusinessPipeline(tmp_path / "business.db", workspace=workspace)
    product = pipeline.create_product("Unsafe page", "Test")
    pipeline.advance_product(product)
    pipeline.advance_product(product)
    artifact = workspace / "unsafe.html"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(
        '<!doctype html><html><head><title>x</title>'
        '<meta name="viewport" content="width=device-width"></head>'
        '<body><main><h1>x</h1><script>alert(1)</script>'
        '<a href="javascript:alert(1)">bad</a></main></body></html>',
        encoding="utf-8",
    )
    pipeline.advance_product(product, qa_notes="Manual review says OK")
    with pytest.raises(ValueError, match="Automatyczna kontrola jakości"):
        pipeline.advance_product(product, artifact_path="unsafe.html", qa_notes="Looks good")
    assert pipeline.list_products()[0]["status"] == "qa"
