<#
.SYNOPSIS
  LIFEKEY local startup (Windows PowerShell). No Docker required (SQLite default).
.DESCRIPTION
  Checks prerequisites, creates venv, installs deps, runs migrations, seeds
  synthetic data, starts backend (FastAPI :8000) + frontend (Next.js :3000).
.EXAMPLE
  .\scripts\start.ps1
#>
param([switch]$SkipInstall, [switch]$NoSeed)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "=== LIFEKEY startup ===" -ForegroundColor Magenta

function Require-Cmd($name, $hint) {
  if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
    Write-Host "MISSING: $name. $hint" -ForegroundColor Red; exit 1
  }
}

Require-Cmd python "Install Python 3.11+ from python.org and tick 'Add to PATH'."
Require-Cmd node "Install Node.js 18+ from nodejs.org."
Require-Cmd npm "Comes with Node.js."

# .env
if (-not (Test-Path (Join-Path $Root ".env"))) {
  Copy-Item (Join-Path $Root ".env.example") (Join-Path $Root ".env")
  Write-Host "Created .env from .env.example (edit secrets before any real use)." -ForegroundColor Yellow
}

# venv
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
  Write-Host "Creating virtual environment..."
  python -m venv (Join-Path $Root ".venv")
}
$Pip = Join-Path $Root ".venv\Scripts\pip.exe"

if (-not $SkipInstall) {
  # Native commands (pip/npm) write harmless notices to stderr; don't let that kill us on Windows PowerShell 5.1.
  $prevPref = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    Write-Host "Installing backend dependencies..."
    & $VenvPython -m pip install --upgrade pip -q 2>&1 | Out-Null
    & $VenvPython -m pip install -r (Join-Path $Root "backend\requirements.txt") 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: pip install reported an error (see output above); continuing - rerun or use -SkipInstall." -ForegroundColor Yellow }
    Write-Host "Installing frontend dependencies..."
    npm --prefix (Join-Path $Root "frontend") install --no-audit --no-fund 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: npm install reported an error (see output above); continuing." -ForegroundColor Yellow }
  } finally {
    $ErrorActionPreference = $prevPref
  }
}

# env for backend process
$env:APP_ENV = "development"
if (-not $env:DATABASE_URL) { $env:DATABASE_URL = "sqlite:///$((Join-Path $Root 'storage\lifekey.db') -replace '\\','/')" }
if (-not $env:STORAGE_DIR) { $env:STORAGE_DIR = Join-Path $Root "storage\files" }
if (-not $env:SECRET_KEY -or $env:SECRET_KEY -eq "change-me-in-production-use-a-long-random-string") {
  # generate a local random secret into .env if still default
  $secret = & $VenvPython -c "import secrets;print(secrets.token_urlsafe(48))"
  (Get-Content (Join-Path $Root ".env")) -replace '^SECRET_KEY=.*', "SECRET_KEY=$secret" | Set-Content (Join-Path $Root ".env")
  $env:SECRET_KEY = $secret
}
$env:PYTHONPATH = Join-Path $Root "backend"

New-Item -ItemType Directory -Force -Path (Join-Path $Root "storage\files") | Out-Null

Write-Host "Running database migrations (Alembic)..."
$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
  & $VenvPython -m alembic -c (Join-Path $Root "migrations\alembic.ini") upgrade head 2>&1 | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed (exit $LASTEXITCODE)." }

  if (-not $NoSeed) {
    Write-Host "Seeding synthetic demonstration data..."
    & $VenvPython -m app.services.seed_cli 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Seeding failed (exit $LASTEXITCODE)." }
  }
} finally {
  $ErrorActionPreference = $prevPref
}

$logDir = Join-Path $Root "storage\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$backendOut = Join-Path $logDir "backend.out.log"; $backendErr = Join-Path $logDir "backend.err.log"
$frontendOut = Join-Path $logDir "frontend.out.log"; $frontendErr = Join-Path $logDir "frontend.err.log"

Write-Host "Starting backend on http://localhost:8000 ..."
# NOTE: '--app-dir backend' (relative) avoids issues with spaces in $Root on Windows.
$backend = Start-Process -FilePath $VenvPython -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000","--app-dir","backend") -WorkingDirectory $Root -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr -PassThru

Write-Host "Starting frontend on http://localhost:3000 ..."
$frontend = Start-Process -FilePath "npm.cmd" -ArgumentList @("run","dev") -WorkingDirectory (Join-Path $Root "frontend") -RedirectStandardOutput $frontendOut -RedirectStandardError $frontendErr -PassThru

Write-Host ""
Write-Host "LIFEKEY running: frontend http://localhost:3000  backend http://localhost:8000/docs" -ForegroundColor Green
Write-Host "Demo password for all demo accounts: LifekeyDemo123!  (synthetic data only)"
Write-Host "Logs: storage\logs\backend.err.log and storage\logs\frontend.out.log"
Write-Host "Press Ctrl+C to stop; closing processes..."
try {
  Wait-Process -Id $backend.Id, $frontend.Id
} finally {
  if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue }
  if ($frontend -and -not $frontend.HasExited) { Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue }
}


