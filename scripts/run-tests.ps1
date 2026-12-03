<# Run backend + available tests. #>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
& $VenvPython -m pytest tests -q
Write-Host "Frontend build check..."
npm --prefix (Join-Path $Root "frontend") run build
