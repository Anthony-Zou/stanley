# One-line installer for Stanley on Windows 10/11, in PowerShell:
#   irm https://raw.githubusercontent.com/Anthony-Zou/stanley/main/get.ps1 | iex
# Installs Git if missing (winget), downloads Stanley to %USERPROFILE%\Stanley, then runs install.ps1.
# Safe to run again: it updates instead of reinstalling.
$ErrorActionPreference = 'Stop'
$Repo = if ($env:STANLEY_REPO) { $env:STANLEY_REPO } else { 'https://github.com/Anthony-Zou/stanley.git' }
$Dest = if ($env:STANLEY_HOME) { $env:STANLEY_HOME } else { Join-Path $env:USERPROFILE 'Stanley' }

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "==> Installing Git" -ForegroundColor Cyan
    winget install --id Git.Git -e --silent --accept-source-agreements --accept-package-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
if (Test-Path (Join-Path $Dest '.git')) {
    Write-Host "==> Updating Stanley in $Dest" -ForegroundColor Cyan
    git -C $Dest pull --ff-only
} else {
    Write-Host "==> Downloading Stanley to $Dest" -ForegroundColor Cyan
    git clone --depth 1 $Repo $Dest
}
if ($LASTEXITCODE -ne 0) { throw "git failed" }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dest 'install.ps1') @args
