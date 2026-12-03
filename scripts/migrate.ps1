<# Run Alembic migrations. #>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$env:PYTHONPATH = Join-Path $Root "backend"
& $VenvPython -m alembic -c (Join-Path $Root "migrations\alembic.ini") upgrade head
