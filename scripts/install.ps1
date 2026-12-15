[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9._-]+$')]
    [string]$VersionTag,
    [string]$InstallDirectory = (Join-Path (Get-Location) "AstraAI")
)
$ErrorActionPreference = "Stop"
$repo = "Shvvit/ai-agent"
$releaseUri = "https://api.github.com/repos/$repo/releases/tags/$VersionTag"
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Python Launcher (py) is required." }
$pythonArgs = $null
foreach ($candidate in @("-3.12", "-3.13")) {
    & py $candidate -c "import sys; assert sys.version_info >= (3,12) and sys.version_info < (3,14)" 2>$null
    if ($LASTEXITCODE -eq 0) { $pythonArgs = $candidate; break }
}
if (-not $pythonArgs) { throw "Python 3.12 or 3.13 is required." }
$release = Invoke-RestMethod -Uri $releaseUri -Headers @{ "Accept" = "application/vnd.github+json" } -TimeoutSec 60
$wheels = @($release.assets | Where-Object { $_.name -match '^astra_ai-.*-py3-none-any\.whlNew-Item -ItemType Directory -Force -Path $InstallDirectory | Out-Null
$InstallDirectory = (Resolve-Path $InstallDirectory).Path
$venv = Join-Path $InstallDirectory ".venv"
if (Test-Path $venv) { throw "Installation target already contains .venv; refusing to overwrite it." }
$download = Join-Path $InstallDirectory $wheel.name
$checksumFile = Join-Path $InstallDirectory "SHA256SUMS"
Invoke-WebRequest -Uri $wheel.browser_download_url -OutFile $download -TimeoutSec 120
Invoke-WebRequest -Uri $checksum.browser_download_url -OutFile $checksumFile -TimeoutSec 120
if (-not (Test-Path $download) -or (Get-Item $download).Length -le 0) { throw "Wheel download failed or produced an empty file." }
$expectedLine = Get-Content $checksumFile | Where-Object { $_ -match ("^[0-9a-fA-F]{64}\s+\*?" + [regex]::Escape($wheel.name) + "$") } | Select-Object -First 1
if (-not $expectedLine) { throw "Wheel checksum is missing from SHA256SUMS." }
$expectedHash = ($expectedLine -split '\s+')[0].ToLowerInvariant()
$actualHash = (Get-FileHash -Algorithm SHA256 $download).Hash.ToLowerInvariant()
if ($actualHash -ne $expectedHash) { throw "Wheel SHA-256 verification failed." }
& py $pythonArgs -m venv $venv
if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed." }
$python = Join-Path $venv "Scripts\python.exe"
& $python -m pip install --no-warn-script-location $download
if ($LASTEXITCODE -ne 0) { throw "Astra installation failed." }
Write-Host "Astra AI $VersionTag installed in $InstallDirectory"
Write-Host "Start it with: & '$venv\Scripts\astra.exe'"
 })
$checksums = @($release.assets | Where-Object { $_.name -eq "SHA256SUMS" })
if ($wheels.Count -ne 1 -or $checksums.Count -ne 1) { throw "Release must contain exactly one Astra wheel and SHA256SUMS." }
$wheel = $wheels[0]
$checksum = $checksums[0]
New-Item -ItemType Directory -Force -Path $InstallDirectory | Out-Null
$InstallDirectory = (Resolve-Path $InstallDirectory).Path
$venv = Join-Path $InstallDirectory ".venv"
$download = Join-Path $InstallDirectory $wheel[0].name
$checksumFile = Join-Path $InstallDirectory "SHA256SUMS"
Invoke-WebRequest -Uri $wheel[0].browser_download_url -OutFile $download
Invoke-WebRequest -Uri $checksums[0].browser_download_url -OutFile $checksumFile
if (-not (Test-Path $download) -or (Get-Item $download).Length -le 0) { throw "Wheel download failed or produced an empty file." }
$expectedLine = Get-Content $checksumFile | Where-Object { $_ -match ("^[0-9a-fA-F]{64}\s+\*?" + [regex]::Escape($wheel[0].name) + "$") } | Select-Object -First 1
if (-not $expectedLine) { throw "Wheel checksum is missing from SHA256SUMS." }
$expectedHash = ($expectedLine -split '\s+')[0].ToLowerInvariant()
$actualHash = (Get-FileHash -Algorithm SHA256 $download).Hash.ToLowerInvariant()
if ($actualHash -ne $expectedHash) { throw "Wheel SHA-256 verification failed." }
& py $pythonArgs -m venv $venv
if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed." }
$python = Join-Path $venv "Scripts\python.exe"
& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $python -m pip install $download
if ($LASTEXITCODE -ne 0) { throw "Astra installation failed." }
Write-Host "Astra AI $VersionTag installed in $InstallDirectory"
Write-Host "Start it with: & '$venv\Scripts\astra.exe'"
