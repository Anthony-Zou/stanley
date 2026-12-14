#!/usr/bin/env bash
# Download free sample VRM avatars (VRM Public License 1.0, see avatar/models/LICENSES.md)
set -euo pipefail
cd "$(dirname "$0")/../avatar/models"
base=https://raw.githubusercontent.com/vrm-c/vrm-specification/master/samples
curl -fL -o Seed-san.vrm "$base/Seed-san/vrm/Seed-san.vrm"
curl -fL -o pixiv-sample.vrm "$base/VRM1_Constraint_Twist_Sample/vrm/VRM1_Constraint_Twist_Sample.vrm"
# VRoid Project sample characters, CC0 (license embedded in each file's VRM meta)
vroid=https://raw.githubusercontent.com/madjin/vrm-samples/master/vroid/beta
for n in Sakurada_Fumiriya HairSample_Male Sendagaya_Shibu Sendagaya_Shino Darkness_Shibu; do
  curl -fL -o "$n.vrm" "$vroid/$n.vrm"
done
ls -la
