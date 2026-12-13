<#
.SYNOPSIS
    Install the optional real local AI engines (OCR, speech, translation).
.DESCRIPTION
    Everything here runs on this machine without API keys. Models are downloaded
    once and then used offline. Safe to re-run.

    Examples:
      .\scripts\setup-local-ai.ps1
      .\scripts\setup-local-ai.ps1 -Translation nllb -Languages en,hi,te
      .\scripts\setup-local-ai.ps1 -Translation argos -Languages en,te,hi
      .\scripts\setup-local-ai.ps1 -SkipOcr -SkipSpeech -Translation none
#>
[CmdletBinding()]
param(
    [ValidateSet("nllb", "argos", "none")]
    [string]$Translation = "nllb",
    [string]$Languages = "en,hi,te,ta,kn,ml,bn,ur",
    [string]$WhisperModel = "small",
    [switch]$SkipOcr,
    [switch]$SkipSpeech
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python venv not found at $python. Run .\scripts\start.ps1 once to create it."
}

Write-Host "Using $python"

if (-not $SkipOcr -or -not $SkipSpeech) {
    Write-Host "`n[1/3] Installing OCR + speech packages (no API keys)..."
    & $python -m pip install --disable-pip-version-check -r (Join-Path $root "backend\requirements-local-ai.txt")
    if ($LASTEXITCODE -ne 0) { throw "pip install failed." }
}

if (-not $SkipSpeech) {
    Write-Host "`n[2/3] Preparing local Whisper model '$WhisperModel'..."
    $env:WHISPER_MODEL = $WhisperModel
    Push-Location (Join-Path $root "backend")
    try {
        & $python -c "from faster_whisper import WhisperModel; WhisperModel('$WhisperModel', device='cpu', compute_type='int8'); print('whisper model ready: $WhisperModel')"
        if ($LASTEXITCODE -ne 0) { Write-Warning "Whisper model download failed; it will retry on first use." }
    } finally { Pop-Location }
}

Write-Host "`n[3/3] Preparing real translation ($Translation)..."
$langs = $Languages.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ }
switch ($Translation) {
    "nllb" {
        & $python -m pip install --disable-pip-version-check "torch>=2.2" "transformers>=4.40" "sentencepiece>=0.1.99" "huggingface-hub>=0.23"
        if ($LASTEXITCODE -ne 0) { throw "Translation dependency install failed." }
        & $python -c "from huggingface_hub import snapshot_download; p=snapshot_download('facebook/nllb-200-distilled-600M'); print('NLLB ready:', p)"
        if ($LASTEXITCODE -ne 0) { Write-Warning "NLLB download did not finish; translation will report 'unavailable' until it does." }
    }
    "argos" {
        & $python -m pip install --disable-pip-version-check "argostranslate>=1.9"
        if ($LASTEXITCODE -ne 0) { throw "argostranslate install failed." }
        $pairs = @()
        foreach ($lang in $langs) {
            if ($lang -ne "en") {
                $pairs += "en-$lang"
                $pairs += "$lang-en"
            }
        }
        $pairArg = ($pairs -join ",")
        Push-Location (Join-Path $root "backend")
        try {
            & $python -c "import sys; from argostranslate import package; package.update_package_index(); avail=package.get_available_packages(); wanted='$pairArg'.split(','); ok=[]; [ok.append(f'{p.from_code}->{p.to_code}') or package.install_from_path(p.download()) for p in avail if f'{p.from_code}-{p.to_code}' in wanted]; print('Argos pairs ready:', ', '.join(ok) if ok else 'none')"
            if ($LASTEXITCODE -ne 0) { Write-Warning "Argos model download failed; translation will retry on first use." }
        } finally { Pop-Location }
    }
    default { Write-Host "Translation skipped (-Translation none)." }
}

Write-Host "`nDone. Capability status: http://localhost:8000/api/v1/system/capabilities"
