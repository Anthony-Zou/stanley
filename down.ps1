# Stop Stanley on Windows: the server, whisper-server and Kokoro (whatever of them is running).
$stopped = 0
$state = Join-Path $PSScriptRoot '.state'
New-Item -ItemType Directory -Force $state | Out-Null
Set-Content -Path (Join-Path $state 'stopping') -Value 'down.ps1'   # tells the server window to close quietly
foreach ($p in 7788, 8178, 8179) {
    Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        $proc = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
        if ($proc -and $proc.ProcessName -match '^(python|pythonw|whisper-server)$') {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            $stopped++
        }
    }
}
if ($stopped) { Write-Host "stanley stopped" } else { Write-Host "stanley was not running" }
