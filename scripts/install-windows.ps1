[CmdletBinding()]
param(
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA "Programs\AstraAI"),
    [switch]$CreateDesktopShortcut
)
$ErrorActionPreference = "Stop"
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
if (-not $pyLauncher) { throw "Nie znaleziono Python Launcher (py). Zainstaluj Python 3.12 lub 3.13." }

$python = $null
foreach ($version in @("-3.12", "-3.13")) {
    & py $version -c "import sys, tkinter; assert (3,12) <= sys.version_info[:2] < (3,14)" 2>$null
    if ($LASTEXITCODE -eq 0) { $python = $version; break }
}
if (-not $python) {
    throw "Astra wymaga Pythona 3.12 lub 3.13 z modułem Tkinter. Python 3.14.6 nie jest obecnie obsługiwany."
}
if ((Test-Path -LiteralPath (Join-Path $InstallDirectory ".venv"))) {
    throw "W katalogu docelowym istnieje już .venv. Użyj odinstalatora lub wybierz inny katalog."
}
New-Item -ItemType Directory -Force -Path $InstallDirectory | Out-Null
$InstallDirectory = (Resolve-Path -LiteralPath $InstallDirectory).Path
$venv = Join-Path $InstallDirectory ".venv"
$created = $false
try {
    & py $python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "Nie udało się utworzyć środowiska Python." }
    $created = $true
    $venvPython = Join-Path $venv "Scripts\python.exe"
    & $venvPython -m pip install --disable-pip-version-check --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Aktualizacja pip nie powiodła się." }
    & $venvPython -m pip install $source
    if ($LASTEXITCODE -ne 0) { throw "Instalacja Astra AI nie powiodła się." }
    $desktopExe = Join-Path $venv "Scripts\astra-desktop.exe"
    if (-not (Test-Path -LiteralPath $desktopExe)) { throw "Nie utworzono pliku uruchomieniowego aplikacji." }

    $startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
    New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut((Join-Path $startMenu "Astra AI.lnk"))
    $shortcut.TargetPath = $desktopExe
    $shortcut.WorkingDirectory = $InstallDirectory
    $shortcut.Description = "Astra AI — lokalna aplikacja desktopowa"
    $shortcut.Save()
    if ($CreateDesktopShortcut) {
        $desktop = [Environment]::GetFolderPath("Desktop")
        $desktopLink = $shell.CreateShortcut((Join-Path $desktop "Astra AI.lnk"))
        $desktopLink.TargetPath = $desktopExe
        $desktopLink.WorkingDirectory = $InstallDirectory
        $desktopLink.Description = "Astra AI — lokalna aplikacja desktopowa"
        $desktopLink.Save()
    }
    Write-Host "Astra AI została zainstalowana."
    Write-Host "Uruchom z menu Start: Astra AI"
    Write-Host "Katalog instalacji: $InstallDirectory"
}
catch {
    if ($created -and (Test-Path -LiteralPath $venv)) { Remove-Item -LiteralPath $venv -Recurse -Force }
    throw
}
