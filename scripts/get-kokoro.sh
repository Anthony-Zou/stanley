#!/usr/bin/env bash
# Kokoro-82M v1.1-zh (Apache-2.0) for natural Chinese voices: ~380 MB of model files plus a
# separate venv, so nothing is added to the system Python. Stanley starts it automatically.
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
M="$DIR/.models/kokoro"; mkdir -p "$M"
B=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1
[ -f "$M/kokoro-v1.1-zh.onnx" ] || curl -fL -o "$M/kokoro-v1.1-zh.onnx" "$B/kokoro-v1.1-zh.onnx"
[ -f "$M/voices-v1.1-zh.bin" ] || curl -fL -o "$M/voices-v1.1-zh.bin" "$B/voices-v1.1-zh.bin"
[ -f "$M/config.json" ] || curl -fL -o "$M/config.json" https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh/resolve/main/config.json
[ -x "$DIR/.venv-kokoro/bin/python" ] || python3 -m venv "$DIR/.venv-kokoro"
"$DIR/.venv-kokoro/bin/pip" install -q kokoro-onnx "misaki[zh]>=0.8.2" soundfile
echo "Kokoro ready. Restart Stanley (./down.sh && ./up.sh) to use it."
