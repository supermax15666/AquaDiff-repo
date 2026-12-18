# Build standalone Windows desktop distribution for AquaDiff-Bench v1.1
# Usage (from repository root):
#   powershell -ExecutionPolicy Bypass -File packaging/build_windows_exe.ps1

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "[1/3] Building AquaDiff-Bench.exe with PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean packaging/aquadiff_desktop.spec

$ExePath = Join-Path $RepoRoot "dist\AquaDiff-Bench\AquaDiff-Bench.exe"
if (-not (Test-Path $ExePath)) {
    throw "Build failed: $ExePath not found."
}

Write-Host "[2/3] Running embedded self-test on built executable..." -ForegroundColor Cyan
& $ExePath --self-test
if ($LASTEXITCODE -ne 0) {
    throw "Self-test failed with exit code $LASTEXITCODE"
}

Write-Host "[3/3] Creating release zip archive..." -ForegroundColor Cyan
$ReleaseDir = Join-Path $RepoRoot "release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null
$ZipPath = Join-Path $ReleaseDir "AquaDiff-Bench-v1.1.0-Windows-x64.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $RepoRoot "dist\AquaDiff-Bench") -DestinationPath $ZipPath -CompressionLevel Optimal

$SizeMB = [Math]::Round((Get-Item $ZipPath).Length / 1MB, 1)
Write-Host "Done! Executable: $ExePath" -ForegroundColor Green
Write-Host "Release archive: $ZipPath ($SizeMB MB)" -ForegroundColor Green
