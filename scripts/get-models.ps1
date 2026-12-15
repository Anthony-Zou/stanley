# Download free sample VRM avatars (VRM Public License 1.0 / CC0, see avatar/models/LICENSES.md). Windows twin of get-models.sh.
$ErrorActionPreference = 'Stop'
$dest = Join-Path $PSScriptRoot '..\avatar\models'
New-Item -ItemType Directory -Force $dest | Out-Null
$base = 'https://raw.githubusercontent.com/vrm-c/vrm-specification/master/samples'
$vroid = 'https://raw.githubusercontent.com/madjin/vrm-samples/master/vroid/beta'
$files = [ordered]@{
    'Seed-san.vrm'     = "$base/Seed-san/vrm/Seed-san.vrm"
    'pixiv-sample.vrm' = "$base/VRM1_Constraint_Twist_Sample/vrm/VRM1_Constraint_Twist_Sample.vrm"
}
foreach ($n in 'Sakurada_Fumiriya', 'HairSample_Male', 'Sendagaya_Shibu', 'Sendagaya_Shino', 'Darkness_Shibu') {
    $files["$n.vrm"] = "$vroid/$n.vrm"
}
foreach ($k in $files.Keys) {
    & curl.exe -fsSL --retry 3 -o (Join-Path $dest $k) $files[$k]
    if ($LASTEXITCODE -ne 0) { throw "download failed: $($files[$k])" }
}
Get-ChildItem $dest -Filter *.vrm | Format-Table Name, Length
