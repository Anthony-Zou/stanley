# Start Stanley on Windows: the server in its own window (close it to stop) + the avatar page.
#   powershell -ExecutionPolicy Bypass -File up.ps1        (or double-click Stanley.cmd)
# Stanley listens, takes notes and talks; it does not drive any terminal agent.
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$Dir = $PSScriptRoot
$Port = 7788

# your own settings (STANLEY_VAULT_DIR, STANLEY_USER, ...), one VAR=value per line; not in git
$envFile = Join-Path $Dir '.env'
if (Test-Path $envFile) {
    foreach ($line in Get-Content -Encoding UTF8 $envFile) {
        $l = $line.Trim()
        if (-not $l -or $l.StartsWith('#')) { continue }
        if ($l.StartsWith('export ')) { $l = $l.Substring(7).Trim() }
        $i = $l.IndexOf('=')
        if ($i -lt 1) { continue }
        $k = $l.Substring(0, $i).Trim()
        $v = $l.Substring($i + 1).Trim()
        if ($v.Length -ge 2 -and (($v[0] -eq '"' -and $v[-1] -eq '"') -or ($v[0] -eq "'" -and $v[-1] -eq "'"))) {
            $v = $v.Substring(1, $v.Length - 2)
        }
        $v = $v.Replace('$HOME', $env:USERPROFILE)
        if ($v.StartsWith('~')) { $v = $env:USERPROFILE + $v.Substring(1) }
        Set-Item -Path "Env:$k" -Value $v
    }
}
if (-not $env:STANLEY_VAULT_DIR) {
    $env:STANLEY_VAULT_DIR = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Stanley Vault'
}
$env:PYTHONUTF8 = '1'   # notes are UTF-8; Windows' default code page is not
$env:Path = "$env:Path;$env:LOCALAPPDATA\Microsoft\WinGet\Links;$env:USERPROFILE\.local\bin"

$py = Join-Path $Dir '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd -or $cmd.Source -match 'WindowsApps') {
        Write-Host "Stanley is not installed yet: run install.ps1 first (or double-click Stanley.cmd)."
        exit 1
    }
    $py = $cmd.Source
}

function Test-Stanley {
    try {
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$Port/healthz" | Out-Null
        return $true
    } catch { return $false }
}

if (-not (Test-Stanley)) {
    # free ports held by a stale Stanley server / whisper-server / Kokoro from an earlier run
    foreach ($p in 7788, 8178, 8179) {
        Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
            $proc = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
            if ($proc -and $proc.ProcessName -match '^(python|pythonw|whisper-server)$') {
                Write-Host "stopping stale $($proc.ProcessName) on :$p"
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            }
        }
    }
    $title = 'Stanley server (close this window to stop Stanley)'
    $stopping = Join-Path $Dir '.state\stopping'   # down.ps1 leaves it, so the window closes quietly
    Remove-Item -Force $stopping -ErrorAction SilentlyContinue
    $inner = "`$host.UI.RawUI.WindowTitle = '$title'; & '$($py.Replace("'", "''"))' -X utf8 '$((Join-Path $Dir 'server.py').Replace("'", "''"))'; " +
             "if (`$LASTEXITCODE -and -not (Test-Path '$($stopping.Replace("'", "''"))')) { Read-Host 'Stanley stopped with an error. Press Enter to close' }"
    # -EncodedCommand: Windows PowerShell 5.1 does not quote Start-Process arguments that contain spaces
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($inner))
    Start-Process -FilePath 'powershell' -WorkingDirectory $Dir -WindowStyle Minimized `
        -ArgumentList "-NoProfile -ExecutionPolicy Bypass -EncodedCommand $enc"
    $ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Milliseconds 500
        if (Test-Stanley) { $ready = $true; break }
    }
    if (-not $ready) { Write-Host "Stanley did not answer on :$Port yet; see the 'Stanley server' window." }
}
Write-Host "Stanley -> http://localhost:$Port"
if (-not $NoBrowser) { Start-Process "http://localhost:$Port" }
