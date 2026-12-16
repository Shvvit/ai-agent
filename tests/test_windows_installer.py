from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_windows_installer_sources_exist_and_reference_desktop_entrypoint():
    spec = (ROOT / "packaging/windows/astra_desktop.spec").read_text(encoding="utf-8")
    iss = (ROOT / "packaging/windows/AstraAI.iss").read_text(encoding="utf-8")
    builder = (ROOT / "scripts/build-windows-installer.ps1").read_text(encoding="utf-8")
    # The spec is evaluated from its own directory, so resolve the entry point
    # against the repository root rather than relying on PyInstaller's cwd.
    assert 'REPO_ROOT = Path(SPECPATH).resolve().parents[2]' in spec
    assert 'ENTRY_POINT = REPO_ROOT / "apps" / "desktop" / "main.py"' in spec
    assert "if not ENTRY_POINT.is_file()" in spec
    assert '[str(ENTRY_POINT)]' in spec
    assert 'pathex=[str(REPO_ROOT)]' in spec
    assert 'name="AstraAI"' in spec
    assert "PrivilegesRequired=lowest" in iss
    assert "AstraAI-Setup" in iss and "{localappdata}" in iss
    assert "AstraAI.exe" in iss
    assert "3.12" in builder and "3.13" in builder
    assert "Get-FileHash" in builder


def test_installer_keeps_model_opt_in_and_excludes_test_frameworks():
    spec = (ROOT / "packaging/windows/astra_desktop.spec").read_text(encoding="utf-8")
    desktop = (ROOT / "apps/desktop/main.py").read_text(encoding="utf-8")
    assert '"pytest"' in spec
    assert "model API wyłączony domyślnie" in desktop
    assert "AI_ENABLED" in desktop
