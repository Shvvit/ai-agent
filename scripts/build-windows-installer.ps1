[CmdletBinding()]
param([string]$Version = "0.2.0", [string]$OutputDirectory = "dist")
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$distRoot = Join-Path $repoRoot $OutputDirectory
$workRoot = Join-Path $repoRoot ".build\pyinstaller"
$desktopDist = Join-Path $distRoot "desktop"
$spec = Join-Path $repoRoot "packaging\windows\astra_desktop.spec"
$iss = Join-Path $repoRoot "packaging\windows\AstraAI.iss"

if ($Version -notmatch '^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$') {
    throw "Version must be semantic, for example 0.2.0."
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python 3.12 or 3.13 is required." }
$pythonVersion = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0 -or $pythonVersion -notin @("3.12", "3.13")) {
    throw "Build requires Python 3.12 or 3.13; found $pythonVersion."
}
$pf86 = [Environment]::GetFolderPath("ProgramFilesX86")
$compilers = @((Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"), (Join-Path $pf86 "Inno Setup 6\ISCC.exe")) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
if (-not $compilers) { throw "Inno Setup 6 compiler (ISCC.exe) is required." }

Push-Location $repoRoot
try {
    & python -m pip install --disable-pip-version-check "pyinstaller>=6.10,<7"
    if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller." }
    foreach ($path in @($desktopDist, $workRoot)) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
    }
    New-Item -ItemType Directory -Force -Path $distRoot | Out-Null
    & python -m PyInstaller --noconfirm --clean --distpath $desktopDist --workpath $workRoot $spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }
    $appExe = Join-Path $desktopDist "AstraAI\AstraAI.exe"
    if (-not (Test-Path -LiteralPath $appExe)) { throw "PyInstaller did not produce AstraAI.exe." }
    # Keep the executable path in a scalar variable before invoking it. This avoids
    # PowerShell interpreting a drive-letter path as a separate command token.
    $compilerPath = [string]($compilers | Select-Object -First 1)
    $compilerArguments = @(
        $iss,
        "/DAppVersion=$Version",
        "/DSourceDir=$desktopDist\AstraAI",
        "/DOutputDir=$distRoot"
    )
    & "$compilerPath" @compilerArguments
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }
    $installer = Join-Path $distRoot "AstraAI-Setup.exe"
    if (-not (Test-Path -LiteralPath $installer)) { throw "Installer output is missing." }
    $hash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath (Join-Path $distRoot "AstraAI-Setup.exe.sha256") -Value "$hash  AstraAI-Setup.exe" -Encoding ascii
}
finally { Pop-Location }
