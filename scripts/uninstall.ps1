[CmdletBinding()]
param([string]$InstallDirectory = (Join-Path (Get-Location) "AstraAI"))
$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $InstallDirectory -PathType Container)) {
    throw "Installation directory does not exist."
}
$root = (Resolve-Path -LiteralPath $InstallDirectory).Path
$venv = Join-Path $root ".venv"
if (-not (Test-Path -LiteralPath $venv -PathType Container)) {
    Write-Host "Astra virtual environment not found; no files changed."
    exit 0
}
$confirmation = Read-Host "This removes only '$venv' and preserves workspace/data. Type REMOVE to continue"
if ($confirmation -cne "REMOVE") {
    Write-Host "Cancelled; no files changed."
    exit 0
}
Remove-Item -LiteralPath $venv -Recurse -Force
Write-Host "Astra virtual environment removed. User data was preserved."
