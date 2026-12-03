<#
.SYNOPSIS
  Package the complete LIFEKEY source into a ZIP.
  Excludes node_modules, virtualenvs, caches, secrets, generated DBs, build artifacts.
.PARAMETER Dest
  Output zip path. Default: $HOME\Projects\LIFEKEY.zip
#>
param([string]$Dest = (Join-Path $HOME "Projects\LIFEKEY.zip"))

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Src = Join-Path $Root "LIFEKEY"
if (-not (Test-Path $Src)) { $Src = $Root }   # allow running from inside project
$Staging = Join-Path $env:TEMP ("lifekey-zip-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $Staging | Out-Null

$excludeDirs = @("node_modules", ".venv", "venv", "__pycache__", ".next", ".git", ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist", "build", "out", ".turbo", ".vercel")
$excludeFiles = @("*.pyc", "*.pyo", "*.db", "*.db-journal", "*.db-wal", "*.db-shm", "*.log", ".env", ".env.local", "*.key", "*.pem", "secrets.*")

robocopy $Src $Staging /MIR /XD $excludeDirs /XF $excludeFiles /NFL /NDL /NJH /NJS | Out-Null

# never ship generated storage content
$storage = Join-Path $Staging "storage"
if (Test-Path $storage) {
  Get-ChildItem $storage -Recurse -File | Where-Object { $_.Name -notin @('.gitkeep', 'README.md') } | Remove-Item -Force
  Get-ChildItem $storage -Recurse -Directory | Sort-Object { $_.FullName.Length } -Descending |
    ForEach-Object { if (@(Get-ChildItem $_.FullName -Force).Count -eq 0) { Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue } }
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
if (Test-Path $Dest) { Remove-Item $Dest -Force }
Compress-Archive -Path (Join-Path $Staging "*") -DestinationPath $Dest -Force
Remove-Item $Staging -Recurse -Force

Write-Host "Created $Dest" -ForegroundColor Green
