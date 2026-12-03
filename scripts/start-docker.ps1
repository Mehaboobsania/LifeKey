<# Docker Compose startup (PostgreSQL + Redis + backend + frontend). Requires Docker Desktop running. #>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Write-Host "Docker not found. Use .\scripts\start.ps1 instead." -ForegroundColor Red; exit 1 }
if (-not (Test-Path (Join-Path $Root ".env"))) { Copy-Item (Join-Path $Root ".env.example") (Join-Path $Root ".env") }
docker compose up --build
