# Kokoro-82M v1.1-zh (Apache-2.0) for natural Chinese voices: ~380 MB of model files plus a separate
# venv, so nothing is added to the system Python. Stanley starts it automatically. Windows twin of get-kokoro.sh.
$ErrorActionPreference = 'Stop'
$Dir = Resolve-Path (Join-Path $PSScriptRoot '..')
$M = Join-Path $Dir '.models\kokoro'
New-Item -ItemType Directory -Force $M | Out-Null
$B = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1'
$files = [ordered]@{
    'kokoro-v1.1-zh.onnx' = "$B/kokoro-v1.1-zh.onnx"
    'voices-v1.1-zh.bin'  = "$B/voices-v1.1-zh.bin"
    'config.json'         = 'https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh/resolve/main/config.json'
}
foreach ($k in $files.Keys) {
    $out = Join-Path $M $k
    if (-not (Test-Path $out)) {
        & curl.exe -fL --retry 3 -o $out $files[$k]
        if ($LASTEXITCODE -ne 0) { throw "download failed: $($files[$k])" }
    }
}
$venv = Join-Path $Dir '.venv-kokoro'
$kpy = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $kpy)) {
    $base = Join-Path $Dir '.venv\Scripts\python.exe'
    if (-not (Test-Path $base)) { $base = 'python' }
    # a venv made from the .venv python uses the same base interpreter
    & $base -c "import sys, venv; venv.create(sys.argv[1], with_pip=True)" $venv
}
& $kpy -m pip install -q --disable-pip-version-check kokoro-onnx "misaki[zh]>=0.8.2" soundfile
if ($LASTEXITCODE -ne 0) { throw "pip failed" }
Write-Host "Kokoro ready. Restart Stanley (down.ps1, then up.ps1) to use it."
