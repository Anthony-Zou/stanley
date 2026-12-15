# Stanley installer for Windows 10/11 (x64). Safe to run again: it skips what is already there.
#   powershell -ExecutionPolicy Bypass -File install.ps1          everything Stanley needs
#   powershell -ExecutionPolicy Bypass -File install.ps1 -All     also Kokoro Chinese voices (~380 MB)
# -Skip leaves out steps by name (tools, qmd, whisper, models, voice, claude, obsidian, shortcuts),
# e.g. -Skip models,claude. Uses winget (built into Windows 10/11) for the tools.
param([switch]$All, [string[]]$Skip = @())
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest is many times slower with the progress bar
$Dir = $PSScriptRoot
$Skip = @($Skip | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim().ToLower() })

function Say($msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }
function Ok($msg) { Write-Host "    [ok] $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "    [!] $msg" -ForegroundColor Yellow }
function Want($step) { -not ($Skip -contains $step) }
function Has($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
# A program run with its error output hidden. (In Windows PowerShell 5.1, redirected error output
# of a program counts as an error, which 'Stop' would turn into a failed install.)
function Quiet {
    $ErrorActionPreference = 'Continue'
    $cmd, $rest = $args
    & $cmd @rest 2>$null
}

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user;$env:LOCALAPPDATA\Microsoft\WinGet\Links;$env:USERPROFILE\.local\bin"
}

function Add-UserPath($folder) {
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not $user) { $user = '' }
    if (($user -split ';') -notcontains $folder) {
        [Environment]::SetEnvironmentVariable('Path', ($user.TrimEnd(';') + ";$folder").TrimStart(';'), 'User')
    }
    if (($env:Path -split ';') -notcontains $folder) { $env:Path += ";$folder" }
}

# winget's "portable" packages (ffmpeg, poppler) are not always linked onto PATH: find the exe and add its folder
function Find-WingetExe($exe) {
    $roots = @("$env:LOCALAPPDATA\Microsoft\WinGet\Packages", "$env:ProgramFiles\WinGet\Packages")
    foreach ($r in $roots) {
        if (Test-Path $r) {
            $hit = Get-ChildItem -Path $r -Filter $exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($hit) { return $hit.DirectoryName }
        }
    }
    return $null
}

function Install-Winget($id, $cmd) {
    if ($cmd -and (Has $cmd)) { Ok $id; return }
    winget install --id $id -e --silent --accept-source-agreements --accept-package-agreements | Out-Host
    Update-SessionPath
    if ($cmd -and -not (Has $cmd)) {
        $found = Find-WingetExe "$cmd.exe"
        if ($found) { Add-UserPath $found }
    }
    if ($cmd -and -not (Has $cmd)) { Warn "$id installed, but '$cmd' is not on PATH yet (open a new window and run this again)" }
    else { Ok $id }
}

function Find-Python {
    $cands = @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe")
    foreach ($c in $cands) { if (Test-Path $c) { return $c } }
    if (Has 'py') {
        $p = Quiet py -3.12 -c "import sys; print(sys.executable)"
        if ($LASTEXITCODE -eq 0 -and $p) { return $p.Trim() }
    }
    $py = Get-Command python -ErrorAction SilentlyContinue
    # the python.exe in WindowsApps is only a link to the Microsoft Store
    if ($py -and $py.Source -notmatch 'WindowsApps') {
        Quiet $py.Source -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" | Out-Null
        if ($LASTEXITCODE -eq 0) { return $py.Source }
    }
    return $null
}

function Get-File($url, $out) {
    if ((Test-Path $out) -and ((Get-Item $out).Length -gt 0)) { Ok (Split-Path $out -Leaf); return }
    # curl.exe ships with Windows 10 1803+; it resumes (-C -) a big download that was cut off
    & curl.exe -fL --retry 3 -C - -o "$out.part" $url
    if ($LASTEXITCODE -ne 0) { throw "download failed: $url" }
    Move-Item -Force "$out.part" $out
    Ok (Split-Path $out -Leaf)
}

if ([Environment]::Is64BitOperatingSystem -eq $false) { Write-Host "Stanley needs 64-bit Windows."; exit 1 }
Update-SessionPath

# ---------------------------------------------------------------- 1
Say "1/7 Tools (winget): Python, ffmpeg, Node.js, Git, Poppler, Ollama"
if (Want 'tools') {
    if (-not (Has 'winget')) {
        Write-Host "winget is missing. Install 'App Installer' from the Microsoft Store, then run this again."
        exit 1
    }
    if (-not (Find-Python)) { Install-Winget 'Python.Python.3.12' $null }
    Install-Winget 'Gyan.FFmpeg' 'ffmpeg'
    Install-Winget 'OpenJS.NodeJS.LTS' 'node'
    Install-Winget 'Git.Git' 'git'          # Claude Code on Windows uses Git Bash
    Install-Winget 'oschwartz10612.Poppler' 'pdftotext'
    Install-Winget 'Ollama.Ollama' 'ollama'
}

# ---------------------------------------------------------------- 2
Say "2/7 Python environment"
$Venv = Join-Path $Dir '.venv'
$VPy = Join-Path $Venv 'Scripts\python.exe'
if (-not (Test-Path $VPy)) {
    $PY = Find-Python
    if (-not $PY) { throw "Python 3.10+ not found. Install it (winget install Python.Python.3.12) and run this again." }
    & $PY -m venv $Venv
}
& $VPy -m pip install -q --disable-pip-version-check --upgrade pip numpy
if ($LASTEXITCODE -ne 0) { throw "pip failed" }
Ok "numpy in .venv"

# ---------------------------------------------------------------- 3
Say "3/7 qmd (local search over your notes)"
if (Want 'qmd') {
    if (Has 'qmd') { Ok 'qmd' }
    elseif (Has 'npm') {
        & npm install -g @tobilu/qmd | Out-Host
        Update-SessionPath
        if (Has 'qmd') { Ok 'qmd' } else { Warn "qmd did not install; Stanley works, but without search over older notes" }
    } else { Warn "Node.js (npm) is missing; skipping qmd" }
}

# ---------------------------------------------------------------- 4
Say "4/7 Speech-to-text: whisper.cpp + models"
$Tools = Join-Path $Dir '.tools\whisper'
$Gpu = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
if (Want 'whisper') {
    if (Test-Path (Join-Path $Tools 'whisper-cli.exe')) { Ok 'whisper.cpp' }
    else {
        $hdr = @{ 'User-Agent' = 'stanley-installer' }
        if ($env:GITHUB_TOKEN) { $hdr['Authorization'] = "Bearer $env:GITHUB_TOKEN" }   # CI: higher rate limit
        # the newest release that has a Windows x64 build (not every release ships one)
        $rels = Invoke-RestMethod -Headers $hdr -Uri 'https://api.github.com/repos/ggml-org/whisper.cpp/releases?per_page=15'
        $rel = $null; $asset = $null; $seen = @()
        foreach ($r in $rels) {
            if ($r.draft -or $r.prerelease) { continue }
            $seen += "$($r.tag_name): " + (($r.assets | ForEach-Object { $_.name }) -join ', ')
            $win = @($r.assets | Where-Object { $_.name -match '\.zip$' -and $_.name -match '(?i)x64|win' -and
                                               $_.name -notmatch '(?i)arm64|aarch64|mac|osx|darwin|ios|linux|xcframework|android|jar' })
            if (-not $win) { continue }
            if ($Gpu) { $asset = $win | Where-Object { $_.name -match '(?i)cublas|cuda' } | Select-Object -Last 1 }
            if (-not $asset) { $asset = $win | Where-Object { $_.name -eq 'whisper-bin-x64.zip' } | Select-Object -First 1 }
            if (-not $asset) { $asset = $win | Where-Object { $_.name -notmatch '(?i)cublas|cuda|blas|vulkan|sycl|hip' } | Select-Object -First 1 }
            if ($asset) { $rel = $r; break }
        }
        if (-not $asset) {
            $seen | Select-Object -First 5 | ForEach-Object { Write-Host "    $_" }
            throw "no Windows build found in the last whisper.cpp releases"
        }
        $tmp = Join-Path ([IO.Path]::GetTempPath()) ("stanley-whisper-" + [guid]::NewGuid())
        New-Item -ItemType Directory -Force $tmp | Out-Null
        Get-File $asset.browser_download_url (Join-Path $tmp $asset.name)
        Expand-Archive -Force (Join-Path $tmp $asset.name) (Join-Path $tmp 'x')
        $cli = Get-ChildItem -Path (Join-Path $tmp 'x') -Filter 'whisper-cli.exe' -Recurse | Select-Object -First 1
        if (-not $cli) { throw "whisper-cli.exe not found in $($asset.name)" }
        New-Item -ItemType Directory -Force $Tools | Out-Null
        Copy-Item -Force -Path (Join-Path $cli.DirectoryName '*') -Destination $Tools -Recurse
        Remove-Item -Recurse -Force $tmp
        Ok "whisper.cpp $($rel.tag_name) ($($asset.name))"
    }
}
if (Want 'models') {
    $M = Join-Path $Dir '.models\whisper'
    New-Item -ItemType Directory -Force $M | Out-Null
    $HF = 'https://huggingface.co'
    if ($Gpu) {   # an NVIDIA card runs the full model fast; on a CPU the quantized one is ~3x smaller
        Get-File "$HF/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin" (Join-Path $M 'ggml-large-v3-turbo.bin')
    } else {
        Get-File "$HF/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin" (Join-Path $M 'ggml-large-v3-turbo-q5_0.bin')
    }
    Get-File "$HF/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin" (Join-Path $M 'ggml-silero-v6.2.0.bin')
}

# ---------------------------------------------------------------- 5
Say "5/7 Voice (Ollama phonon) and 3D characters"
if (Want 'voice') {
    if (Has 'ollama') {
        Quiet ollama list | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Start-Process -WindowStyle Hidden -FilePath 'ollama' -ArgumentList 'serve'
            for ($i = 0; $i -lt 30; $i++) { Start-Sleep 1; Quiet ollama list | Out-Null; if ($LASTEXITCODE -eq 0) { break } }
        }
        if ((Quiet ollama list) -match '^phonon') { Ok 'phonon' } else { & ollama pull phonon | Out-Host }
    } else { Warn "Ollama is missing; Stanley speaks with Windows' own voices instead" }
}
if (Get-ChildItem -Path (Join-Path $Dir 'avatar\models') -Filter '*.vrm' -ErrorAction SilentlyContinue) { Ok 'characters' }
else { & (Join-Path $Dir 'scripts\get-models.ps1') | Out-Null; Ok '7 sample characters' }
if ($All) { & (Join-Path $Dir 'scripts\get-kokoro.ps1') }

# ---------------------------------------------------------------- 6
Say "6/7 Claude (Stanley's replies; runs with no tools)"
if (Want 'claude') {
    if (Has 'claude') { Ok 'Claude CLI' }
    else {
        # the official native installer: claude.exe in %USERPROFILE%\.local\bin
        Invoke-RestMethod 'https://claude.ai/install.ps1' | Invoke-Expression
        Add-UserPath "$env:USERPROFILE\.local\bin"
        if (Has 'claude') { Ok 'Claude CLI installed (sign in once with: claude)' }
        else { Warn "Claude CLI did not install; see https://code.claude.com/docs/en/setup" }
    }
}

# ---------------------------------------------------------------- 7
Say "7/7 Memory (Obsidian vault + qmd search) and shortcuts"
$Vault = $env:STANLEY_VAULT_DIR
if (-not $Vault) { $Vault = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Stanley Vault' }
$env:STANLEY_VAULT_DIR = $Vault
$env:PYTHONUTF8 = '1'
Push-Location $Dir
try { & $VPy -c "import stanley, panel; stanley.ensure_scaffold(); panel.ensure_defaults()" } finally { Pop-Location }
if ($LASTEXITCODE -ne 0) { throw "could not create the vault in $Vault" }
Ok "vault: $Vault (Daily, Reading, Personas, People, Welcome note)"

if (Has 'qmd') {
    # register the vault with qmd unless a collection already points at this folder
    $vaultFull = [IO.Path]::GetFullPath($Vault).TrimEnd('\')
    $names = @(); $has = $null
    foreach ($line in (Quiet qmd collection list)) {
        if ($line -match '^(\S+) \(qmd://') {
            $c = $Matches[1]; $names += $c
            $show = (Quiet qmd collection show $c) | Where-Object { $_ -match '^\s*Path:\s*(.+)$' } | Select-Object -First 1
            if ($show -and ($show -match '^\s*Path:\s*(.+)$')) {
                $p = $Matches[1].Trim()
                try { if ([IO.Path]::GetFullPath($p).TrimEnd('\') -ieq $vaultFull) { $has = $c } } catch { }
            }
        }
    }
    if (-not $has) {
        $name = 'vault'; if ($names -contains 'vault') { $name = 'stanley-vault' }
        Quiet qmd collection add $Vault --name $name | Out-Null
    }
    Quiet qmd update | Out-Null
    Ok 'qmd search over the vault'
}

if (Want 'obsidian') {
    $obs = @("$env:LOCALAPPDATA\Programs\Obsidian\Obsidian.exe", "$env:ProgramFiles\Obsidian\Obsidian.exe")
    if ($obs | Where-Object { Test-Path $_ }) { Ok 'Obsidian' }
    elseif ($env:STANLEY_NO_OBSIDIAN -eq '1') { Ok 'Obsidian skipped (STANLEY_NO_OBSIDIAN=1)' }
    else { Install-Winget 'Obsidian.Obsidian' $null }
}

if (Want 'shortcuts') {
    $shell = New-Object -ComObject WScript.Shell
    $targets = @([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) ''))
    foreach ($t in $targets) {
        $lnk = $shell.CreateShortcut((Join-Path $t 'Stanley.lnk'))
        $lnk.TargetPath = Join-Path $Dir 'Stanley.cmd'
        $lnk.WorkingDirectory = $Dir
        $lnk.Description = 'Stanley: your digital twin'
        $lnk.Save()
    }
    Ok 'Stanley on the Desktop and in the Start menu'
}
Set-Content -Path (Join-Path $Dir '.installed') -Value (Get-Date -Format s)

Write-Host ""
Write-Host "Stanley is ready." -ForegroundColor Green
Write-Host "  * Double-click Stanley on your Desktop (or Start menu), or run: .\up.ps1"
Write-Host "  * First start: sign in to Claude once (run: claude), and your browser asks for the microphone."
Write-Host "  * Your notes live in: $Vault (open it in Obsidian with 'Open folder as vault')."
Write-Host "  * Hold Space on the page to talk."
Write-Host "Optional: install.ps1 -All   for natural Chinese voices (Kokoro)"
