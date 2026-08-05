# Build Tauri MSI on Windows (PowerShell).
$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location (Join-Path $Root "desktop")

if (-not (Test-Path "node_modules")) {
  npm install
}

npm run build:windows
Write-Host "Artifacts under desktop\src-tauri\target\release\bundle\msi\"
