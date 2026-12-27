<#
.SYNOPSIS
  Allow phones on the same Wi-Fi/LAN to reach the LIFEKEY frontend (default TCP 3000).
.DESCRIPTION
  Windows Firewall blocks inbound connections by default, so a QR code pointing at
  http://<this-pc-lan-ip>:3000 will not open on a phone until TCP 3000 is allowed.
  This script adds a scoped inbound rule for the local subnet only (not the whole
  internet). It needs Administrator rights. If it is run from a normal PowerShell
  window it explains how to relaunch elevated; it does not silently change policy.

  The backend stays bound to 127.0.0.1:8000. The Next.js frontend proxies /api/* to
  it server-side, so only the frontend port (3000) needs to be reachable.

  For access from another network, do not expose 3000 publicly - use a tunnel
  (Cloudflare Tunnel, ngrok, ...) and set PUBLIC_BASE_URL in .env instead.
.EXAMPLE
  # In an Administrator PowerShell:
  .\scripts\allow-lan-firewall.ps1

.EXAMPLE
  .\scripts\allow-lan-firewall.ps1 -Port 3000 -Remove
#>
[CmdletBinding()]
param(
  [int]$Port = 3000,
  [switch]$Remove,
  [switch]$Status
)

$ErrorActionPreference = "Stop"
$ruleName = "LIFEKEY frontend TCP $Port (LocalSubnet)"

if ($Status) {
  $rules = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
  if ($rules) {
    $rules | Select-Object DisplayName, Enabled, Profile, Direction, Action | Format-Table -AutoSize
    $rules | Get-NetFirewallPortFilter | Select-Object Protocol, LocalPort | Format-Table -AutoSize
  } else {
    Write-Host "No LIFEKEY firewall rule found for TCP $Port." -ForegroundColor Yellow
  }
  exit 0
}

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  Write-Host "Administrator rights are required to change Windows Firewall rules." -ForegroundColor Yellow
  Write-Host ""
  Write-Host "Open PowerShell as Administrator (right-click > Run as administrator) and run:" -ForegroundColor Yellow
  Write-Host "  Set-Location `"$PSScriptRoot\..`""
  if ($Remove) {
    Write-Host "  .\scripts\allow-lan-firewall.ps1 -Port $Port -Remove"
  } else {
    Write-Host "  .\scripts\allow-lan-firewall.ps1 -Port $Port"
  }
  Write-Host ""
  Write-Host "Or start an elevated PowerShell directly from here:"
  $argsList = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Port $Port"
  if ($Remove) { $argsList += " -Remove" }
  Write-Host "  Start-Process powershell -Verb RunAs -ArgumentList '$argsList'"
  exit 1
}

if ($Remove) {
  $existing = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
  if ($existing) {
    $existing | Remove-NetFirewallRule
    Write-Host "Removed firewall rule: $ruleName" -ForegroundColor Green
  } else {
    Write-Host "No firewall rule named '$ruleName' was present." -ForegroundColor Yellow
  }
  exit 0
}

# Recreate the rule so repeated runs stay idempotent.
Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue | Remove-NetFirewallRule | Out-Null

New-NetFirewallRule `
  -DisplayName $ruleName `
  -Description "Allow phones on the same LAN to open the local LIFEKEY frontend (Next.js proxy). Scoped to LocalSubnet." `
  -Direction Inbound `
  -Action Allow `
  -Protocol TCP `
  -LocalPort $Port `
  -RemoteAddress LocalSubnet `
  -Profile Any `
  -Enabled True | Out-Null

Write-Host "Added firewall rule: $ruleName (inbound TCP $Port from LocalSubnet only)" -ForegroundColor Green
Write-Host ""
Write-Host "Current network profiles:" -ForegroundColor Cyan
Get-NetConnectionProfile | Select-Object InterfaceAlias, Name, NetworkCategory | Format-Table -AutoSize

$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
  Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
  Select-Object -ExpandProperty IPAddress
if ($ips) {
  Write-Host "Try these URLs from a phone on the same Wi-Fi:" -ForegroundColor Cyan
  foreach ($ip in $ips) { Write-Host "  http://${ip}:${Port}" }
}
Write-Host ""
Write-Host "Notes:"
Write-Host " - Both the backend (127.0.0.1:8000) and frontend (port $Port) must stay running."
Write-Host " - If your phone still cannot connect, the Wi-Fi may have 'AP/client isolation' enabled; use a phone hotspot or a tunnel (PUBLIC_BASE_URL)."
Write-Host " - Remove this rule later with: .\scripts\allow-lan-firewall.ps1 -Port $Port -Remove"
