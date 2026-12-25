from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_windows_installer_sources_exist_and_reference_desktop_entrypoint():
    spec = (ROOT / "packaging/windows/astra_desktop.spec").read_text(encoding="utf-8")
    iss = (ROOT / "packaging/windows/AstraAI.iss").read_text(encoding="utf-8")
    builder = (ROOT / "scripts/build-windows-installer.ps1").read_text(encoding="utf-8")

    # SPECPATH is the directory containing the .spec file. Verify the exact
    # parent calculation against this repository's real packaging directory.
    spec_dir = (ROOT / "packaging/windows").resolve()
    assert spec_dir.parents[1] == ROOT.resolve()
    assert spec_dir.parents[2] != ROOT.resolve()
    assert "REPO_ROOT = Path(SPECPATH).resolve().parents[1]" in spec
    assert 'ENTRY_POINT = REPO_ROOT / "apps" / "desktop" / "main.py"' in spec
    assert "if not ENTRY_POINT.is_file()" in spec
    assert "[str(ENTRY_POINT)]" in spec
    assert "pathex=[str(REPO_ROOT)]" in spec
    assert 'name="AstraAI"' in spec

    assert "PrivilegesRequired=lowest" in iss
    assert "AstraAI-Setup" in iss and "{localappdata}" in iss
    assert "AstraAI.exe" in iss
    assert "3.12" in builder and "3.13" in builder
    assert "Get-FileHash" in builder
    assert "$compilerPath = [string]($compilers | Select-Object -First 1)" in builder
    assert '& "$compilerPath" @compilerArguments' in builder
    assert "$compilerArguments = @(" in builder


def test_installer_keeps_model_opt_in_and_excludes_test_frameworks():
    spec = (ROOT / "packaging/windows/astra_desktop.spec").read_text(encoding="utf-8")
    desktop = (ROOT / "apps/desktop/main.py").read_text(encoding="utf-8")
    assert '"pytest"' in spec
    assert "model API wyłączony domyślnie" in desktop
    assert "AI_ENABLED" in desktop


def test_installers_validate_release_asset_origin_and_https_redirects():
    shell = (ROOT / "scripts/install.sh").read_text(encoding="utf-8")
    powershell = (ROOT / "scripts/install.ps1").read_text(encoding="utf-8")
    assert "urlsplit" in shell
    assert 'url.hostname != "github.com"' in shell
    assert 'url.scheme != "https"' in shell
    assert "releases/download/{sys.argv[2]}/" in shell
    assert "--proto '=https'" in shell
    assert "--proto-redir '=https'" in shell
    assert 'assetUri.Host -ne "github.com"' in powershell
    assert 'assetUri.Scheme -ne "https"' in powershell
    assert '$expectedPrefix = "/$repo/releases/download/$VersionTag/"' in powershell
