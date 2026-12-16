from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

# PyInstaller resolves relative paths against the .spec file's directory.
# Anchor every application path to the repository root instead.
REPO_ROOT = Path(SPECPATH).resolve().parents[2]
ENTRY_POINT = REPO_ROOT / "apps" / "desktop" / "main.py"
if not ENTRY_POINT.is_file():
    raise FileNotFoundError(f"Astra Desktop entry point not found: {ENTRY_POINT}")

datas = []
binaries = []
hiddenimports = []
for package in ("pydantic", "pydantic_settings", "httpx", "rich", "psutil"):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden
datas += collect_data_files("apps.web")

a = Analysis(
    [str(ENTRY_POINT)],
    pathex=[str(REPO_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "IPython", "jupyter", "notebook", "matplotlib", "numpy", "scipy", "torch", "tensorflow"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="AstraAI", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="AstraAI")
