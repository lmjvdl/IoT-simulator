# Build the frozen Django backend on Windows (PowerShell).
$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Backend = Join-Path $Root "backend"
$OutDir = Join-Path $Root "desktop\src-tauri\resources"
$Python = if ($env:IOT_SIMULATOR_PYTHON) { $env:IOT_SIMULATOR_PYTHON } else { Join-Path $Root ".venv\Scripts\python.exe" }

if (-not (Test-Path $Python)) {
  $Python = (Get-Command python).Source
}

Set-Location $Backend
& $Python -m pip install -q -r requirements.txt
& $Python -m PyInstaller --noconfirm --clean iot_simulator_backend.spec

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
Copy-Item "dist\iot-simulator-backend.exe" (Join-Path $OutDir "iot-simulator-backend.exe") -Force
Write-Host "Wrote $(Join-Path $OutDir 'iot-simulator-backend.exe')"
