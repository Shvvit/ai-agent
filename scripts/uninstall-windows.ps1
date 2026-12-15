[CmdletBinding()]
param([string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA "Programs\AstraAI"))
$ErrorActionPreference = "Stop"
$resolved = (Resolve-Path -LiteralPath $InstallDirectory -ErrorAction Stop).Path
$expectedRoot = (Resolve-Path -LiteralPath (Join-Path $env:LOCALAPPDATA "Programs")).Path
$expectedPrefix = $expectedRoot.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
if (-not $resolved.StartsWith($expectedPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Dla bezpieczeństwa odinstalator działa wyłącznie w katalogu Programs bieżącego użytkownika."
}
$confirmation = Read-Host "To usunie aplikację Astra AI z $resolved. Dane workspace i bazy pozostaną. Wpisz REMOVE"
if ($confirmation -cne "REMOVE") { Write-Host "Anulowano."; exit 0 }
$venv = Join-Path $resolved ".venv"
if (Test-Path -LiteralPath $venv) { Remove-Item -LiteralPath $venv -Recurse -Force }
$startLink = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Astra AI.lnk"
if (Test-Path -LiteralPath $startLink) { Remove-Item -LiteralPath $startLink -Force }
$desktopLink = Join-Path ([Environment]::GetFolderPath("Desktop")) "Astra AI.lnk"
if (Test-Path -LiteralPath $desktopLink) { Remove-Item -LiteralPath $desktopLink -Force }
Write-Host "Usunięto aplikację i skróty. Pozostałe pliki użytkownika nie zostały usunięte."
